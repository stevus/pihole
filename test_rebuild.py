import sqlite3
import tempfile
import unittest
from pathlib import Path

from rebuild import read_lists, replace_lists


class RebuildTests(unittest.TestCase):
    def database(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript('''
            PRAGMA foreign_keys=ON;
            CREATE TABLE "group" (id INTEGER PRIMARY KEY, name TEXT UNIQUE, enabled INTEGER);
            INSERT INTO "group" VALUES (0, 'Default', 1), (1, 'Filtered', 1);
            CREATE TABLE client (id INTEGER PRIMARY KEY);
            INSERT INTO client VALUES (7);
            CREATE TABLE adlist (id INTEGER PRIMARY KEY, address TEXT UNIQUE,
                                 enabled INTEGER, comment TEXT, type INTEGER);
            CREATE TABLE domainlist (id INTEGER PRIMARY KEY, domain TEXT);
            CREATE TABLE adlist_by_group (adlist_id REFERENCES adlist(id),
                                         group_id REFERENCES "group"(id),
                                         UNIQUE(adlist_id, group_id));
            CREATE TABLE domainlist_by_group (domainlist_id REFERENCES domainlist(id),
                                             group_id REFERENCES "group"(id));
            CREATE TABLE gravity (domain TEXT, adlist_id REFERENCES adlist(id));
            CREATE TABLE antigravity (domain TEXT, adlist_id REFERENCES adlist(id));
            INSERT INTO adlist VALUES (1, 'old', 1, '', 0);
            INSERT INTO domainlist VALUES (1, 'old.example');
            INSERT INTO adlist_by_group VALUES (1, 1);
            INSERT INTO domainlist_by_group VALUES (1, 1);
            INSERT INTO gravity VALUES ('old.example', 1);
            INSERT INTO antigravity VALUES ('allowed.example', 1);
            CREATE TRIGGER default_adlist_group AFTER INSERT ON adlist BEGIN
                INSERT INTO adlist_by_group VALUES (NEW.id, 0);
            END;
        ''')
        return db

    def test_replacement_removes_old_rules_and_preserves_clients_groups(self):
        db = self.database()
        sources = [('file:///new.txt', 'new')]
        replace_lists(db, sources)
        replace_lists(db, sources)
        self.assertEqual(db.execute('SELECT address FROM adlist').fetchall(), [('file:///new.txt',)])
        for table in ('domainlist', 'domainlist_by_group', 'gravity', 'antigravity'):
            self.assertEqual(db.execute(f'SELECT count(*) FROM {table}').fetchone(), (0,))
        self.assertEqual(db.execute('SELECT group_id FROM adlist_by_group').fetchall(), [(1,)])
        self.assertEqual(db.execute('SELECT * FROM client').fetchall(), [(7,)])
        self.assertEqual(db.execute('SELECT * FROM "group"').fetchall(),
                         [(0, 'Default', 1), (1, 'Filtered', 1)])
        self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_failed_insert_rolls_back_deletions(self):
        db = self.database()
        with self.assertRaises(sqlite3.IntegrityError):
            replace_lists(db, [('duplicate', 'a'), ('duplicate', 'b')])
        self.assertEqual(db.execute('SELECT address FROM adlist').fetchall(), [('old',)])
        self.assertEqual(db.execute('SELECT domain FROM gravity').fetchall(), [('old.example',)])
        self.assertEqual(db.execute('SELECT domain FROM domainlist').fetchall(), [('old.example',)])

    def test_missing_or_disabled_filtered_group_leaves_lists_intact(self):
        for change in ('UPDATE "group" SET enabled=0 WHERE id=1',
                       'UPDATE "group" SET name=\'Other\' WHERE id=1'):
            db = self.database()
            db.execute(change)
            db.commit()
            with self.assertRaisesRegex(ValueError, 'Filtered group'):
                replace_lists(db, [('file:///new.txt', 'new')])
            self.assertEqual(db.execute('SELECT address FROM adlist').fetchall(), [('old',)])
            self.assertEqual(db.execute('SELECT domain FROM gravity').fetchall(), [('old.example',)])

    def test_invalid_missing_and_empty_sources_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / 'lists.txt'
            source = root / 'hosts.txt'
            config.write_text('hosts.txt\n')
            with self.assertRaises(FileNotFoundError):
                read_lists(config)
            for content in ('', '# empty\n', 'bad entry\n'):
                source.write_text(content)
                with self.assertRaises(ValueError):
                    read_lists(config)
            source.write_text('0.0.0.0 ads.example # comment\n')
            self.assertEqual(read_lists(config), [('hosts.txt', {'ads.example'})])


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Private evidence only. No database access. Every exception remains nonzero."""
import json
import re
import sys


def validate(evidence):
    """Reject incomplete files rather than comparing whichever fields survived."""
    for schema_key, table_key in (('schema', 'all_tables'), ('projection_schema', 'original_tables')):
        schema, tables = evidence[schema_key], evidence[table_key]
        if not isinstance(schema, dict) or not schema or tables.keys() != schema.keys():
            raise ValueError()
        for table, definition in schema.items():
            if not re.fullmatch(r'[A-Za-z0-9_]+', table):
                raise ValueError()
            columns, pk = definition['columns'], definition['pk']
            if not columns or not pk or not set(pk) <= set(columns):
                raise ValueError()
            if any(not re.fullmatch(r'[A-Za-z0-9_]+', c) for c in columns):
                raise ValueError()
            record = tables[table]
            if type(record['count']) is not int or record['count'] < 0:
                raise ValueError()
            if record['columns_sha256'].keys() != dict.fromkeys(columns).keys():
                raise ValueError()
            if any(not re.fullmatch(r'[0-9a-f]{64}', d) for d in [record['pk_sha256'], *record['columns_sha256'].values()]):
                raise ValueError()


def main():
    if len(sys.argv) != 3:
        raise ValueError()
    with open(sys.argv[1], encoding='utf-8') as f:
        before = json.load(f)
    with open(sys.argv[2], encoding='utf-8') as f:
        after = json.load(f)
    if before['format'] != 'dla-fingerprint-v2' or after['format'] != before['format']:
        raise ValueError()
    validate(before)
    validate(after)
    if before['encoding'] != after['encoding'] or after['projection_schema'] != before['schema']:
        raise ValueError()
    for key in ('session', 'php_version', 'pdo_client_version'):
        if before[key] != after[key]:
            raise ValueError()
    differences = []
    old_tables, new_tables = before['all_tables'], after['original_tables']
    if old_tables.keys() != new_tables.keys():
        differences.append(('inventory', 'table-set'))
    for table, old in old_tables.items():
        new = new_tables.get(table, {})
        for key in ('count', 'pk_sha256', 'columns_sha256'):
            if key == 'columns_sha256':
                for column, digest in old[key].items():
                    if digest != new.get(key, {}).get(column):
                        differences.append((table, column))
            elif old[key] != new.get(key):
                differences.append((table, key))
    originals_match = not differences
    # Report full-table additions too; never silently excuse audit/history/transients.
    for table, full in after['all_tables'].items():
        if table not in before['all_tables']:
            differences.append((table, 'added-table'))
        elif full != after['original_tables'][table]:
            differences.append((table, 'full-table-differs-from-original-projection'))
    for table, old in before['schema'].items():
        if old != after['schema'].get(table):
            differences.append((table, 'schema-definition'))
    for table, field in differences:
        print(table, field)  # identifiers only, never cells/hashes/credentials
    if not differences:
        print('Exact original data and schema match.')
    elif originals_match:
        print('Original primary keys and columns match; schema/additions require reconciliation.')
    return int(bool(differences))


if __name__ == '__main__':
    try:
        result = main()
    except Exception:
        print('Invalid or incompatible private evidence.', file=sys.stderr)
        result = 2
    sys.exit(result)

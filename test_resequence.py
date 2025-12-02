from db import init_db, get_transactions, add_transaction, delete_transaction

init_db()
rows = get_transactions()
print('Initial rows:')
for r in rows:
    print(dict(r))

# Ensure at least 5 rows exist
if len(rows) < 5:
    for i in range(5 - len(rows)):
        add_transaction(f'SID{i}', f'Name{i}', f'Book{i}', '2025-12-01 10:00:00', '2025-12-08')

rows = get_transactions()
print('\nAfter ensuring >=5 rows:')
for r in rows:
    print(dict(r))

# Attempt to delete id 3 (if exists)
print('\nAttempting to delete id=3')
deleted = delete_transaction(3)
print('Deleted:', deleted)

rows = get_transactions()
print('\nRows after delete:')
for r in rows:
    print(dict(r))

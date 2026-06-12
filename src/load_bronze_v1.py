import psycopg2
import pandas as pd
from dotenv import load_dotenv
import os

load_dotenv()

DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')

# Test 1: Direct connection and insert
print("="*80)
print("DIAGNOSTIC TEST - Direct PostgreSQL Connection")
print("="*80)

try:
    # Create connection
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )
    
    conn.autocommit = False  # We'll control commit manually
    cursor = conn.cursor()
    
    # Test 1: Simple insert
    print("\n1. Testing simple INSERT...")
    try:
        cursor.execute("INSERT INTO bronze.accounts_raw (account_id, source_file) VALUES ('TEST123', 'test.csv')")
        conn.commit()
        print("   ✓ Insert successful and committed")
        
        # Verify
        cursor.execute("SELECT COUNT(*) FROM bronze.accounts_raw")
        count = cursor.fetchone()[0]
        print(f"   ✓ Total rows in accounts_raw: {count}")
        
        # Clean up test data
        cursor.execute("DELETE FROM bronze.accounts_raw WHERE account_id = 'TEST123'")
        conn.commit()
        print("   ✓ Test data cleaned up")
        
    except Exception as e:
        print(f"   ✗ Insert failed: {e}")
        conn.rollback()
    
    # Test 2: Check table permissions
    print("\n2. Checking table permissions...")
    cursor.execute("""
        SELECT 
            table_schema,
            table_name,
            privilege_type
        FROM information_schema.role_table_grants 
        WHERE table_schema = 'bronze'
        AND grantee = current_user
        LIMIT 10
    """)
    permissions = cursor.fetchall()
    if permissions:
        print("   Current user permissions:")
        for perm in permissions:
            print(f"   - {perm[0]}.{perm[1]}: {perm[2]}")
    else:
        print("   No specific permissions found - might be using role inheritance")
    
    # Test 3: Check if user can see the tables
    print("\n3. Checking table existence...")
    cursor.execute("""
        SELECT 
            table_schema,
            table_name,
            table_type
        FROM information_schema.tables
        WHERE table_schema = 'bronze'
        ORDER BY table_name
    """)
    tables = cursor.fetchall()
    print(f"   Tables found in bronze schema:")
    for table in tables:
        print(f"   - {table[1]} ({table[2]})")
    
    # Test 4: Try INSERT with pandas
    print("\n4. Testing pandas to_sql with explicit commit...")
    test_df = pd.DataFrame({
        'account_id': ['PANDAS_TEST_1', 'PANDAS_TEST_2'],
        'source_file': ['test_pandas.csv', 'test_pandas.csv']
    })
    
    from sqlalchemy import create_engine
    from urllib.parse import quote_plus
    
    encoded_password = quote_plus(DB_PASSWORD)
    engine = create_engine(f"postgresql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}")
    
    try:
        # Try with different methods
        test_df.to_sql('accounts_raw', con=engine, schema='bronze', if_exists='append', index=False)
        print("   ✓ pandas to_sql completed")
        
        # Verify
        cursor.execute("SELECT COUNT(*) FROM bronze.accounts_raw WHERE account_id LIKE 'PANDAS_TEST_%'")
        pandas_count = cursor.fetchone()[0]
        print(f"   ✓ Pandas test rows found: {pandas_count}")
        
        # Clean up
        cursor.execute("DELETE FROM bronze.accounts_raw WHERE account_id LIKE 'PANDAS_TEST_%'")
        conn.commit()
        print("   ✓ Pandas test data cleaned up")
        
    except Exception as e:
        print(f"   ✗ pandas to_sql failed: {e}")
        conn.rollback()
    
    # Test 5: Check if there's a rollback trigger
    print("\n5. Checking for triggers that might rollback...")
    cursor.execute("""
        SELECT 
            tgname as trigger_name,
            tgrelid::regclass as table_name,
            tgtype,
            tgfoid::regproc as function_name
        FROM pg_trigger
        WHERE tgrelid::regclass::text LIKE 'bronze.%'
    """)
    triggers = cursor.fetchall()
    if triggers:
        print("   WARNING: Triggers found that could affect inserts:")
        for trigger in triggers:
            print(f"   - {trigger[0]} on {trigger[1]} -> {trigger[3]}")
    else:
        print("   No triggers found")
    
    # Test 6: Check default privileges
    print("\n6. Checking default privileges...")
    cursor.execute("""
        SELECT 
            defaclobjtype,
            defaclacl
        FROM pg_default_acl
    """)
    def_acl = cursor.fetchall()
    if def_acl:
        print("   Default ACLs found:", def_acl)
    else:
        print("   No default ACLs")
    
    cursor.close()
    conn.close()
    
except Exception as e:
    print(f"\nFATAL ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*80)
print("DIAGNOSTIC COMPLETE")
print("="*80)
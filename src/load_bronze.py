import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
import pandas as pd
from urllib.parse import quote_plus
import psycopg2
import logging
from datetime import datetime

load_dotenv()

DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
encoded_password = quote_plus(DB_PASSWORD)

Base_DIR = r'D:\DATA-ENGINEERING CLASS\MyProjectDE'
DATA_DIR = os.path.join(Base_DIR, 'data')
LOG_DIR = os.path.join(Base_DIR, 'logs')

# Create logs directory if it doesn't exist
os.makedirs(LOG_DIR, exist_ok=True)

# Try direct psycopg2 connection instead
def loadcsv_to_bronze_direct(file_name, table_name):
    try:
        print(f"\nProcessing {file_name} -> {table_name}...")
        
        file_path = os.path.join(DATA_DIR, file_name)
        df = pd.read_csv(file_path, dtype=str)
        df["source_file"] = file_name
        
        print(f"  Read {len(df)} rows from CSV")
        print(f"  Columns: {df.columns.tolist()}")
        
        # Direct PostgreSQL connection
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        
        # Set autocommit
        conn.autocommit = True
        
        cursor = conn.cursor()
        
        # Insert rows one by one to see which one fails
        inserted = 0
        failed = 0
        
        for idx, row in df.iterrows():
            try:
                # Convert row to tuple
                values = tuple(row)
                # Build INSERT statement dynamically
                placeholders = ','.join(['%s'] * len(row))
                columns = ','.join(df.columns)
                insert_query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
                
                cursor.execute(insert_query, values)
                inserted += 1
                
                if inserted % 1000 == 0:
                    print(f"  Inserted {inserted} rows...")
                    
            except Exception as e:
                failed += 1
                if failed <= 5:  # Show first 5 errors
                    print(f"  Error on row {idx}: {e}")
                    print(f"  Row data: {row.to_dict()}")
                if failed == 1:
                    # Check table structure
                    cursor.execute(f"""
                        SELECT column_name, data_type 
                        FROM information_schema.columns 
                        WHERE table_name = '{table_name.split('.')[-1]}'
                        AND table_schema = 'bronze'
                        ORDER BY ordinal_position
                    """)
                    print(f"\n  Expected columns in {table_name}:")
                    for col in cursor.fetchall():
                        print(f"    {col[0]}: {col[1]}")
                    
                    print(f"\n  CSV columns: {df.columns.tolist()}")
                    
        cursor.close()
        conn.close()
        
        print(f"  Successfully inserted {inserted} rows, failed {failed} rows")
        
        # Logging
        #log_dir = os.path.join(Base_DIR, 'logs')
        #os.makedirs(log_dir, exist_ok=True)
        #log_file = os.path.join(log_dir, 'bronze_table_ingestion.log')
        #log_message = f"{pd.Timestamp.now()}: Ingested {len(df)} records from {file_name} into {table_name}\n"
        
        #with open(log_file, 'a') as f:
            #f.write(log_message)




        # Verify
        conn2 = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASSWORD
        )
        cursor2 = conn2.cursor()
        cursor2.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor2.fetchone()[0]
        cursor2.close()
        conn2.close()
        
        print(f"  VERIFICATION: {table_name} now has {count} rows")
        
    except Exception as e:
        print(f"FATAL ERROR: {e}")
        import traceback
        traceback.print_exc()

#####################LOGGING SETUP#####################
''' def setup_logging(table_name=None):
    """Setup logging for each table"""
    log_file = os.path.join(LOG_DIR, f'ingestion_{datetime.now().strftime("%Y%m%d")}.log')
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()  # Also print to console
        ]
    )
    return logging.getLogger(__name__)

def log_table_status(table_name, operation, row_count=None, status="SUCCESS", error=None):
    """Log table operation status"""
    logger = logging.getLogger(__name__)
    
    if status == "SUCCESS":
        if row_count is not None:
            logger.info(f"✓ {table_name} - {operation}: {row_count} rows affected")
        else:
            logger.info(f"✓ {table_name} - {operation}: Completed successfully")
    else:
        logger.error(f"✗ {table_name} - {operation}: FAILED - {error}")

def verify_table_count(table_name):
    """Verify and return current row count in table"""
    engine=create_engine(f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}")
    try:
        with engine.connect() as conn:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
            count = result.scalar()
            return count
    except Exception as e:
        logging.error(f"Failed to verify {table_name}: {e}")
        return -1
    '''
##########################LOGGING ENDs#############################

def main():
    print("Starting main function...")
    
    # Truncate tables
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
        user=DB_USER, password=DB_PASSWORD
    )
    conn.autocommit = True
    cursor = conn.cursor()
    
    tables = ['bronze.accounts_raw', 'bronze.customers_raw', 
              'bronze.branches_raw', 'bronze.transactions_raw']
    
    for table in tables:
        try:
            cursor.execute(f"TRUNCATE TABLE {table} CASCADE")
            print(f"Truncated {table}")
        except Exception as e:
            print(f"Error truncating {table}: {e}")
    
    cursor.close()
    conn.close()
    
    # Load CSV files
    loadcsv_to_bronze_direct('accounts.csv', 'bronze.accounts_raw')
    loadcsv_to_bronze_direct('customers.csv', 'bronze.customers_raw')
    loadcsv_to_bronze_direct('branches.csv', 'bronze.branches_raw')
    loadcsv_to_bronze_direct('transactions.csv', 'bronze.transactions_raw')
    
    print("\nAll operations completed!")

if __name__ == "__main__":
    main()
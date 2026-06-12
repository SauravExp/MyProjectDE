import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
import pandas as pd
from urllib.parse import quote_plus
import psycopg2
from psycopg2.extras import execute_values
import logging
from datetime import datetime
import traceback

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

# Setup logging
def setup_logging():
    """Setup logging configuration"""
    log_file = os.path.join(LOG_DIR, f'ingestion_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

logger = setup_logging()

def verify_table_count(table_name):
    """Verify and return current row count in table"""
    try:
        conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASSWORD
        )
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        return count
    except Exception as e:
        logger.error(f"Failed to verify {table_name}: {e}")
        return -1

def loadcsv_to_bronze_direct(file_name, table_name):
    """Load CSV file using direct psycopg2 connection with batch insert"""
    start_time = datetime.now()
    logger.info("="*80)
    logger.info(f"STARTING INGESTION: {table_name}")
    logger.info(f"Source File: {file_name}")
    logger.info(f"Start Time: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("-"*80)
    
    try:
        # Check if file exists
        file_path = os.path.join(DATA_DIR, file_name)
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"CSV file not found: {file_path}")
        
        file_size = os.path.getsize(file_path) / 1024 / 1024
        logger.info(f"File path: {file_path}")
        logger.info(f"File size: {file_size:.2f} MB")
        
        # Read CSV
        logger.info("Reading CSV file...")
        df = pd.read_csv(file_path, dtype=str)
        df["source_file"] = file_name
        
        rows_read = len(df)
        cols_count = len(df.columns)
        logger.info(f"CSV Read: {rows_read:,} rows, {cols_count} columns")
        logger.info(f"Columns: {', '.join(df.columns.tolist())}")
        
        # Replace NaN with None for PostgreSQL
        df = df.where(pd.notnull(df), None)
        
        # Check for null values
        null_counts = df.isnull().sum()
        if null_counts.sum() > 0:
            logger.warning(f"Null values found: {null_counts[null_counts > 0].to_dict()}")
        
        # Direct PostgreSQL connection
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        
        # Set autocommit to TRUE - this is critical
        conn.autocommit = True
        logger.info("Autocommit mode enabled")
        
        cursor = conn.cursor()
        
        # Get column list
        columns = df.columns.tolist()
        columns_str = ', '.join(columns)
        
        # Create the INSERT template for execute_values
        # Note: %s is a placeholder for the entire row tuple
        insert_query = f"INSERT INTO {table_name} ({columns_str}) VALUES %s"
        
        # Convert DataFrame to list of tuples
        data_tuples = [tuple(row) for row in df.to_numpy()]
        
        logger.info(f"Starting batch insert with {len(data_tuples)} rows...")
        
        # Use execute_values for efficient batch insert
        try:
            # Execute in batches of 1000
            batch_size = 1000
            inserted = 0
            
            for i in range(0, len(data_tuples), batch_size):
                batch = data_tuples[i:i+batch_size]
                execute_values(cursor, insert_query, batch)
                inserted += len(batch)
                logger.info(f"  Progress: Inserted {inserted:,}/{rows_read:,} rows ({inserted/rows_read*100:.1f}%)")
            
            cursor.close()
            conn.close()
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            # Verify final count
            logger.info("Verifying final row count...")
            final_count = verify_table_count(table_name)
            
            # Log success/failure
            logger.info("-"*80)
            if inserted > 0 and final_count > 0:
                logger.info(f"[SUCCESS] INGESTION COMPLETE: {table_name}")
                logger.info(f"   Rows read from CSV: {rows_read:,}")
                logger.info(f"   Rows inserted: {inserted:,}")
                logger.info(f"   Final DB count: {final_count:,}")
                logger.info(f"   Duration: {duration:.2f} seconds")
                logger.info(f"   Speed: {inserted/duration:.0f} rows/second")
            elif inserted > 0 and final_count == 0:
                logger.error(f"[CRITICAL] Rows were inserted ({inserted}) but final count is 0!")
                logger.error("This suggests a rollback or trigger is deleting data immediately")
                logger.error("Checking for triggers or RLS policies...")
                
                # Check for triggers
                try:
                    check_conn = psycopg2.connect(
                        host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                        user=DB_USER, password=DB_PASSWORD
                    )
                    check_cursor = check_conn.cursor()
                    check_cursor.execute("""
                        SELECT tgname, tgtype, tgfoid::regproc
                        FROM pg_trigger
                        WHERE tgrelid = %s::regclass
                    """, (table_name,))
                    triggers = check_cursor.fetchall()
                    if triggers:
                        logger.error(f"   Triggers found on {table_name}: {triggers}")
                    check_cursor.close()
                    check_conn.close()
                except Exception as e:
                    logger.error(f"   Error checking triggers: {e}")
            else:
                logger.error(f"[FAILED] No rows inserted for {table_name}")
            
            logger.info("="*80)
            
            # Write to audit log
            audit_log = os.path.join(LOG_DIR, 'audit_log.csv')
            audit_data = {
                'timestamp': end_time,
                'table_name': table_name,
                'source_file': file_name,
                'rows_read': rows_read,
                'rows_inserted': inserted,
                'final_count': final_count,
                'duration_seconds': duration,
                'status': 'SUCCESS' if inserted > 0 and final_count > 0 else 'FAILED'
            }
            
            audit_df = pd.DataFrame([audit_data])
            if os.path.exists(audit_log):
                audit_df.to_csv(audit_log, mode='a', header=False, index=False, encoding='utf-8')
            else:
                audit_df.to_csv(audit_log, index=False, encoding='utf-8')
            
            return inserted, final_count
            
        except Exception as e:
            logger.error(f"Batch insert failed: {e}")
            logger.error(traceback.format_exc())
            
            # Try row by row insert as fallback
            logger.info("Attempting row-by-row insert as fallback...")
            inserted = 0
            failed = 0
            
            for idx, row in enumerate(data_tuples):
                try:
                    cursor.execute(insert_query, (row,))
                    inserted += 1
                    if inserted % 1000 == 0:
                        logger.info(f"  Progress: Inserted {inserted:,} rows...")
                except Exception as row_error:
                    failed += 1
                    if failed <= 5:
                        logger.error(f"  Row {idx} failed: {row_error}")
            
            cursor.close()
            conn.close()
            
            final_count = verify_table_count(table_name)
            logger.info(f"Row-by-row insert complete: {inserted} inserted, {failed} failed, final count: {final_count}")
            
            return inserted, final_count
        
    except Exception as e:
        logger.error(f"FATAL ERROR in {table_name}: {e}")
        logger.error(traceback.format_exc())
        return 0, -1

def main():
    """Main function to orchestrate the ingestion process"""
    
    logger.info("="*80)
    logger.info("DATA INGESTION PIPELINE STARTED")
    logger.info(f"Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Data Directory: {DATA_DIR}")
    logger.info(f"Log Directory: {LOG_DIR}")
    logger.info(f"Database: {DB_HOST}:{DB_PORT}/{DB_NAME}")
    logger.info("="*80)
    
    # Check data directory
    if not os.path.exists(DATA_DIR):
        logger.error(f"Data directory not found: {DATA_DIR}")
        return
    
    # List available CSV files
    csv_files = [f for f in os.listdir(DATA_DIR) if f.endswith('.csv')]
    logger.info(f"CSV files found: {csv_files}")
    
    tables_config = [
        ('accounts.csv', 'bronze.accounts_raw'),
        ('customers.csv', 'bronze.customers_raw'),
        ('branches.csv', 'bronze.branches_raw'),
        ('transactions.csv', 'bronze.transactions_raw')
    ]
    
    # Check current table status before truncation
    logger.info("\n" + "-"*40)
    logger.info("CURRENT TABLE STATUS (BEFORE TRUNCATION):")
    logger.info("-"*40)
    for file_name, table_name in tables_config:
        count = verify_table_count(table_name)
        if count >= 0:
            logger.info(f"  {table_name}: {count:,} rows")
        else:
            logger.warning(f"  {table_name}: Table may not exist")
    
    # Truncate tables
    logger.info("\n" + "-"*40)
    logger.info("TRUNCATING TABLES...")
    logger.info("-"*40)
    
    try:
        conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
            user=DB_USER, password=DB_PASSWORD
        )
        conn.autocommit = True
        cursor = conn.cursor()
        
        # Truncate in reverse order for foreign keys
        truncate_order = [
            'bronze.transactions_raw',
            'bronze.accounts_raw', 
            'bronze.customers_raw',
            'bronze.branches_raw'
        ]
        
        for table in truncate_order:
            try:
                cursor.execute(f"TRUNCATE TABLE {table} CASCADE")
                logger.info(f"  [OK] Truncated: {table}")
            except Exception as e:
                logger.warning(f"  [WARNING] Could not truncate {table}: {e}")
        
        cursor.close()
        conn.close()
        logger.info("Truncation completed")
        
    except Exception as e:
        logger.error(f"Failed to truncate tables: {e}")
        return
    
    # Load CSV files
    logger.info("\n" + "="*80)
    logger.info("STARTING DATA INGESTION")
    logger.info("="*80)
    
    total_start = datetime.now()
    results = {}
    
    for file_name, table_name in tables_config:
        inserted, final_count = loadcsv_to_bronze_direct(file_name, table_name)
        results[table_name] = {
            'inserted': inserted,
            'final_count': final_count,
            'status': 'SUCCESS' if inserted > 0 and final_count > 0 else 'FAILED'
        }
    
    total_end = datetime.now()
    total_duration = (total_end - total_start).total_seconds()
    
    # Final Summary
    logger.info("\n" + "="*80)
    logger.info("INGESTION SUMMARY REPORT")
    logger.info("="*80)
    logger.info(f"Total Duration: {total_duration:.2f} seconds")
    logger.info(f"End Time: {total_end.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("-"*80)
    
    total_inserted = 0
    success_count = 0
    
    for table_name, result in results.items():
        if result['status'] == 'SUCCESS':
            success_count += 1
            total_inserted += result['final_count']
            logger.info(f"[SUCCESS] {table_name}: {result['final_count']:,} rows")
        else:
            logger.error(f"[FAILED] {table_name}: inserted={result['inserted']:,}, final_count={result['final_count']:,}")
    
    logger.info("-"*80)
    logger.info(f"Success Rate: {success_count}/{len(tables_config)} tables")
    logger.info(f"Total Rows Ingested: {total_inserted:,}")
    
    # Final verification
    logger.info("\n" + "-"*40)
    logger.info("FINAL VERIFICATION (ALL TABLES):")
    logger.info("-"*40)
    for file_name, table_name in tables_config:
        final_count = verify_table_count(table_name)
        logger.info(f"  {table_name}: {final_count:,} rows")
    
    # Save summary report
    summary_file = os.path.join(LOG_DIR, f'summary_{datetime.now().strftime("%Y%m%d_%H%M%S")}.txt')
    with open(summary_file, 'w', encoding='utf-8') as f:
        f.write("="*80 + "\n")
        f.write("INGESTION PIPELINE SUMMARY\n")
        f.write("="*80 + "\n")
        f.write(f"Start Time: {total_start.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"End Time: {total_end.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total Duration: {total_duration:.2f} seconds\n")
        f.write("-"*80 + "\n")
        
        for table_name, result in results.items():
            f.write(f"{result['status']}: {table_name} - {result['final_count']:,} rows\n")
        
        f.write("-"*80 + "\n")
        f.write(f"Successful Tables: {success_count}/{len(tables_config)}\n")
        f.write(f"Total Rows: {total_inserted:,}\n")
        f.write("="*80 + "\n")
    
    logger.info(f"\nDetailed summary saved to: {summary_file}")
    logger.info("="*80)
    logger.info("DATA INGESTION PIPELINE COMPLETED")
    logger.info("="*80)

if __name__ == "__main__":
    main()
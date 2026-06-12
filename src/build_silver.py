import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
import psycopg2
from psycopg2.extras import execute_values
from urllib.parse import quote_plus

load_dotenv()
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
enncode_password = quote_plus(DB_PASSWORD)

engine=create_engine(f"postgresql+psycopg2://{DB_USER}:{enncode_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}")

def execute_sql(sql):
    with engine.begin() as conn:
        conn.execute(text(sql))


def build_silver_branches():
    #with engine.connect() as conn:
     #   conn.execute(text("TRUNCATE TABLE silver.branches"))
     #   conn.execute(text("""
    print("▶ Building silver.dim_branch ...")
    ##1. Clear existing data
    execute_sql("TRUNCATE TABLE silver.dim_branch CASCADE;")
    try: 
         sql="""
            INSERT INTO silver.dim_branch (branch_id, branch_code, branch_name, city, province)
            
            SELECT DISTINCT branch_id::INTEGER, branch_code,
            INITCAP(TRIM(branch_name)) AS branch_name,
            INITCAP(TRIM(city)) AS city,
            INITCAP(TRIM(province)) AS province
            FROM bronze.branches_raw
                WHERE branch_id IS NOT NULL
        """
         execute_sql(sql)
         print("Silver.dim_branch built successfully.")

    except Exception as e:
            print(f"Error occurred: While Building silver.dim_branch:{e}")
            

def build_silver_customers():
    try:
        print("▶ Building silver.dim_customers ...")
        # 1. Clear existing data
        execute_sql("TRUNCATE TABLE silver.dim_customer CASCADE;")
        sql="""
            INSERT INTO silver.dim_customer (customer_id,customer_code,full_name,gender,date_of_birth,email,phone_number,city,kyc_status,created_at,updated_at)
            SELECT DISTINCT customer_id::INTEGER, customer_code,
            INITCAP(TRIM(full_name)) AS full_name,
            INITCAP(TRIM(gender)) AS gender,
            TO_DATE(date_of_birth, 'YYYY-MM-DD') AS date_of_birth,
            TRIM(email) AS email,
            TRIM(phone_number) AS phone_number,
            INITCAP(TRIM(city)) AS city,
            TRIM(kyc_status) AS kyc_status,
            TO_TIMESTAMP(created_at, 'YYYY-MM-DD HH24:MI:SS') AS created_at,
            TO_TIMESTAMP(updated_at, 'YYYY-MM-DD HH24:MI:SS') AS updated_at 
            FROM bronze.customers_raw
                WHERE customer_id IS NOT NULL

        """
        execute_sql(sql)
        print("Silver.dim_customers built successfully.")
    except Exception as e:
        print(f"Error occurred: While Building silver.dim_customers:{e}")


def build_silver_accounts():
    try:
        print("▶ Building silver.dim_accounts ...")
        # 1. Clear existing data
        execute_sql("TRUNCATE TABLE silver.dim_account CASCADE;")
        sql="""
            INSERT INTO silver.dim_account (account_id,account_number,customer_id,branch_id,account_type,account_status,opened_date,current_balance)
            SELECT DISTINCT account_id::INTEGER, account_number,
            customer_id::INTEGER, branch_id::INTEGER,
            TRIM(account_type) AS account_type,
            TRIM(account_status) AS account_status,
            TO_DATE(opened_date, 'YYYY-MM-DD') AS opened_date,
            current_balance::NUMERIC AS current_balance
            FROM bronze.accounts_raw
                WHERE account_id IS NOT NULL
        """
        execute_sql(sql)
    except Exception as e:
        print(f"Error occurred: While Building silver.dim_accounts:{e}")


def build_silver_transactions():
    try:
        # 1. Clear existing data
        execute_sql("TRUNCATE TABLE silver.fact_transaction CASCADE;")
        print("▶ Building silver.dim_transactions ...")
        sql="""
            INSERT INTO silver.fact_transaction (transaction_id,transaction_reference,account_id,transaction_date,transaction_type,amount,currency,channel,merchant_name,created_at)
            SELECT DISTINCT transaction_id::INTEGER, transaction_reference,
            account_id::INTEGER,
            TO_TIMESTAMP(transaction_date, 'YYYY-MM-DD HH24:MI:SS') AS transaction_date,
            TRIM(transaction_type) AS transaction_type,
            amount::NUMERIC AS amount,
            TRIM(currency) AS currency,
            TRIM(channel) AS channel,
            TRIM(merchant_name) AS merchant_name,
            TO_TIMESTAMP(created_at, 'YYYY-MM-DD HH24:MI:SS') AS created_at
            FROM bronze.transactions_raw
                WHERE transaction_id IS NOT NULL
            """
        execute_sql(sql)
    except Exception as e:
        print(f"Error occurred: While Building silver.dim_transactions:{e}")


def main():
    build_silver_branches()
    build_silver_customers()
    build_silver_accounts()
    build_silver_transactions()

if __name__ == "__main__":
    main()

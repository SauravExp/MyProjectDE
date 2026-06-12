import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
load_dotenv()

DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
encode_password = quote_plus(DB_PASSWORD)

engine=create_engine(f"postgresql+psycopg2://{DB_USER}:{encode_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}")

def execute_sql(sql):
    with engine.begin() as conn:
        conn.execute(text(sql))

def build_gold_transaction_summary():
    print("▶ Building gold.transaction_summary ...")
   
    try:
        sql = """
    TRUNCATE TABLE gold.daily_transaction_summary;
    
    INSERT INTO gold.daily_transaction_summary(
        transaction_date,
        branch_name,
        account_type,
        transaction_type,
        transaction_count,
        total_amount,
        average_amount
    )
    SELECT
        ft.transaction_date::DATE AS transaction_date,
        db.branch_name,
        da.account_type,
        ft.transaction_type,
        COUNT(*) AS transaction_count,
        SUM(ft.amount) AS total_amount,
        AVG(ft.amount) AS average_amount
        FROM silver.fact_transaction ft
        JOIN silver.dim_account da
            ON ft.account_id=da.account_id
        JOIN silver.dim_branch db
            ON da.branch_id=db.branch_id
        GROUP BY
        ft.transaction_date::DATE,
        db.branch_name,
        da.account_type,
        ft.transaction_type;
    """
        execute_sql(sql)
    except Exception as e:
        print(f"Error occurred: While Building gold.transaction_summary:{e}")


def build_gold_360_view():
    print("▶ Building gold.customer_360_view ...")
    try:
        sql="""
         TRUNCATE TABLE gold.customer_360;
        Insert into gold.customer_360(customer_id,customer_code,full_name,city,kyc_status,total_accounts,total_transactions,total_transaction_amount,last_transaction_date,customer_segment,created_at)
        SELECT 
            dc.customer_id,
            dc.customer_code,
            dc.full_name,
            dc.city,
            dc.kyc_status,
            COUNT(DISTINCT da.account_id) AS total_accounts,
            COUNT(DISTINCT CASE WHEN da.account_status = 'Active' THEN 'Active' 
                                when da.account_status IS NULL THEN 'No Status'
                                when da.account_status != 'Active' THEN 'Inactive'
                                when da.account_status ='Dormant' THEN 'Dormant'
                                when da.account_status ='Closed' THEN 'Closed'
                                else 'Unknown Status'
            END) AS active_accounts,
            COUNT(DISTINCT ft.transaction_id) AS total_transactions,
            COALESCE(SUM(ft.amount), 0) AS total_transaction_amount,
            MAX(ft.transaction_date) AS last_transaction_date,
            CASE 
                WHEN COALESCE(SUM(ft.amount), 0) >= 300000 THEN 'High Value'
                WHEN COALESCE(SUM(ft.amount), 0) >= 100000 THEN 'Medium Value'
                ELSE 'Regular'
            END AS customer_segment,
            CURRENT_TIMESTAMP AS created_at
        FROM silver.dim_customer dc
        LEFT JOIN silver.dim_account da ON dc.customer_id = da.customer_id
        LEFT JOIN silver.fact_transaction ft ON da.account_id = ft.account_id
        GROUP BY dc.customer_id, dc.customer_code, dc.full_name, dc.city, dc.kyc_status
        
        """
        execute_sql(sql)
    except Exception as e:
        print(f"Error occurred: While Building gold.customer_360_view:{e}")

def build_branch_performance_summary():
    print("▶ Building gold.branch_performance_summary ...")
    try:
        sql="""
        CREATE OR REPLACE VIEW gold.branch_performance_summary AS
        SELECT 
            db.branch_id,
            db.branch_name,
            COUNT(DISTINCT a.account_id) AS total_accounts,
            SUM(CASE WHEN t.transaction_type = 'debit' THEN t.amount::NUMERIC ELSE 0 END) AS total_debits,
            SUM(CASE WHEN t.transaction_type = 'credit' THEN t.amount::NUMERIC ELSE 0 END) AS total_credits
        FROM silver.dim_branch db
        LEFT JOIN silver.dim_account a ON db.branch_id = a.branch_id
        LEFT JOIN silver.fact_transaction t ON a.account_id = t.account_id
        GROUP BY db.branch_id, db.branch_name
        """
        execute_sql(sql)
    except Exception as e:
        print(f"Error occurred: While Building gold.branch_performance_summary:{e}")

def main():
    build_gold_transaction_summary()
    #build_gold_top_customers()
    build_gold_360_view()
    build_branch_performance_summary()

if __name__ == "__main__":
    main()
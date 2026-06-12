extract_orders>> clean_orders >> load_orders >> validate_orders

These are the four task that i have to execute --> airflow.
Airflow itself not a data processing engine.
-----
Apache kafka - event stremaing

airflow batch oriented data processing.
streaming system ko lagi airflow use gardeaunaum...
---------------------
DAG:
Direct Acyclic Graph.
DAg bhitra huncha task haru.
extract_orders>> clean_orders >> load_orders >> validate_orders
1 unit of work.
DAG RUN:
1 execution of DAG RUN.
Single dag run ma partiucalr task  execute bhaKO cha--> task instance(bhancha)
Retry,
Catch up(Using catchup we can do backfilling using airflow)

DAG PROCESSOR: Process Dag File,file parsing etc.
Schedular: main process of airflow,schedule check garcha, Dependences haru check garcha.. 
Workers Or Processor: depends upon the executor, as local process execute bhaErako.
Air Flow Euta system ma execute garne and aaru system ma aaru aaru system haru rakhera kamgarna sakincha.. 
MetaData Database: DAG ko sabi information 
UI/AI: Obsers, incept, run,pause, visibilty monitor garna sakincha.. 

1. Dag is Parsed.
2. Schedular sees schedule is dues.
3. DAG run is created.
4. Task are queued 
5. Executor runs/distributor work
6. Task state and logs are created
7. UI shows progress and history.

Executors: Where task actually run.
The schedular  decides what  task should  run.
--Sequential Executor:
 ONe task at a time.
 --- Local Executor:
    Prallel processes on one machine.
good for local/dev and small setups
--Celery Executor:
    Task distributor to work machines
        Good for scaling without kubernetes
--Kubernetes Executor:
    Dynamically Scalling 

DBT pani Airflow mai rakhera garchau.. 

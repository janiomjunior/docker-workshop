import pandas as pd
import click
from sqlalchemy import create_engine

@click.command()
@click.option('--pg-user', default='root')
@click.option('--pg-pass', default='root')
@click.option('--pg-host', default='pgdatabase')
@click.option('--pg-port', default='5432')
@click.option('--pg-db', default='ny_taxi')
@click.option('--file', default='green_tripdata_2025-11.parquet')
@click.option('--target-table', default='green_taxi_data_2025_11')
def main(pg_user, pg_pass, pg_host, pg_port, pg_db, file, target_table):

    engine = create_engine(
        f'postgresql://{pg_user}:{pg_pass}@{pg_host}:{pg_port}/{pg_db}'
    )

    print(f"Reading parquet: {file}")
    df = pd.read_parquet(file)

    print(f"Rows: {len(df)}")
    df.to_sql(
        target_table,
        engine,
        if_exists="replace",
        index=False,
        method="multi",
        chunksize=10000
    )

    print(f"Loaded into table: {target_table}")

if __name__ == "__main__":
    main()

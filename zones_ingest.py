import pandas as pd
import click
from sqlalchemy import create_engine

@click.command()
@click.option('--pg-user', default='root')
@click.option('--pg-pass', default='root')
@click.option('--pg-host', default='pgdatabase')
@click.option('--pg-port', default='5432')
@click.option('--pg-db', default='ny_taxi')
@click.option('--file', default='taxi_zone_lookup.csv')
@click.option('--target-table', default='taxi_zone_lookup')
def main(pg_user, pg_pass, pg_host, pg_port, pg_db, file, target_table):
    engine = create_engine(f'postgresql://{pg_user}:{pg_pass}@{pg_host}:{pg_port}/{pg_db}')
    df = pd.read_csv(file)
    df.to_sql(target_table, engine, if_exists="replace", index=False)
    print(f"Loaded {len(df)} rows into {target_table}")

if __name__ == "__main__":
    main()

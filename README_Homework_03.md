--Queries to create external table and create a table in BQ using Yellow Taxi Trip Records

CREATE OR REPLACE EXTERNAL TABLE `zoomcamp.yellow_taxi_external`
OPTIONS (
  format = 'PARQUET',
  uris = [
    'gs://kestra-zoomcamp-janio-demo/yellow_tripdata_2024-*.parquet'
  ]
);


CREATE OR REPLACE TABLE `zoomcamp.yellow_taxi`
AS
SELECT *
FROM `zoomcamp.yellow_taxi_external`;


--Question 02

SELECT
  COUNT(DISTINCT PULocationID) AS distinct_pu_locations
FROM `zoomcamp.yellow_taxi_external`;


SELECT
  COUNT(DISTINCT PULocationID) AS distinct_pu_locations
FROM `zoomcamp.yellow_taxi`;

--Question 03

SELECT
  PULocationID
FROM `zoomcamp.yellow_taxi`;

SELECT
  PULocationID,
  DOLocationID
FROM `zoomcamp.yellow_taxi`;

--Question 04

SELECT count(*)
FROM `zoomcamp.yellow_taxi`
WHERE fare_amount = 0;

--Question 05

CREATE OR REPLACE TABLE `zoomcamp.yellow_taxi_optimized`
PARTITION BY DATE(tpep_dropoff_datetime)
CLUSTER BY VendorID AS
SELECT *
FROM `zoomcamp.yellow_taxi`;

--Question 06

SELECT distinct(VendorID)
FROM `zoomcamp.yellow_taxi`
WHERE tpep_dropoff_datetime BETWEEN '2024-03-01' AND '2024-03-15';

SELECT distinct(VendorID)
FROM `zoomcamp.yellow_taxi_optimized`
WHERE tpep_dropoff_datetime BETWEEN '2024-03-01' AND '2024-03-15';
Overview
========

Welcome to Astronomer! This project was generated after you ran 'astro dev init' using the Astronomer CLI. This readme describes the contents of the project, as well as how to run Apache Airflow on your local machine.

Project Contents
================

Your Astro project contains the following files and folders:

- dags: This folder contains the Python files for your Airflow Dags:
    - `weather_hourly`: The real pipeline (extract, transform, load), at minute 15 of every hour. Each run processes the hour of its own logical date, so it can be backfilled.
    - `weather_smoke`: Manual check that the container can import the pipeline, write to `data/` and reach AWS. Run it after changing the setup.
    - `hello_weather`: Minimal learning Dag with hardcoded data.
- docker-compose.override.yml: Mounts this repository and `~/.aws` into the scheduler, where tasks run, and loads `../.env`.
- Dockerfile: This file contains a versioned Astro Runtime Docker image that provides a differentiated Airflow experience. If you want to execute other commands or overrides at runtime, specify them here.
- include: This folder contains any additional files that you want to include as part of your project. It is empty by default.
- packages.txt: Install OS-level packages needed for your project by adding them to this file. It is empty by default.
- requirements.txt: Install Python packages needed for your project by adding them to this file. It is empty by default.
- plugins: Add custom or community plugins for your project to this file. It is empty by default.
- airflow_settings.yaml: Use this local-only file to specify Airflow Connections, Variables, and Pools instead of entering them in the Airflow UI as you develop Dags in this project.

First-Time Setup
================

1. Create `.env` in the repository root with `WEATHER_BUCKET` (see `.env.example`), and log in to AWS with `aws login --profile weather`.
2. Let the container write to `data/`. Tasks run as uid 50000 (`astro`), but the folder belongs to you. From the repository root:

   ```bash
   mkdir -p data
   setfacl -R -m u:50000:rwX,d:u:50000:rwX,d:u:$(id -u):rwX data
   ```

   The `d:` entries are defaults for new files, so you and the container can both use files the other creates.
3. The container also needs read and write access to `~/.aws`, because refreshed login tokens are saved there. On WSL, if `~/.aws` links to the Windows drive (`/mnt/c/...`), this already works. On a normal Linux folder, grant uid 50000 access in the same way. If the login cache is later recreated with mode 600, grant it again.
4. After `astro dev start`, trigger `weather_smoke`. It should print `write: ok` and your AWS identity.

Do not run the cron job and `weather_hourly` at the same time: both write the same files.

To backfill, set the limit explicitly, because backfills ignore the Dag's `max_active_runs` and default to 10:

```bash
astro dev run backfill create --dag-id weather_hourly \
  --from-date 2026-12-31T00:00:00+00:00 --to-date 2027-01-01T23:59:00+00:00 \
  --max-active-runs 2
```

Deploy Your Project Locally
===========================

Start Airflow on your local machine by running 'astro dev start'.

This command will spin up five Docker containers on your machine, each for a different Airflow component:

- Postgres: Airflow's Metadata Database
- Scheduler: The Airflow component responsible for monitoring and triggering tasks
- Dag Processor: The Airflow component responsible for parsing Dags
- API Server: The Airflow component responsible for serving the Airflow UI and API
- Triggerer: The Airflow component responsible for triggering deferred tasks

When all five containers are ready the command will open the browser to the Airflow UI at http://localhost:8080/. You should also be able to access your Postgres Database at 'localhost:5432/postgres' with username 'postgres' and password 'postgres'.

Note: If you already have either of the above ports allocated, you can either [stop your existing Docker containers or change the port](https://www.astronomer.io/docs/astro/cli/troubleshoot-locally#ports-are-not-available-for-my-local-airflow-webserver).

Deploy Your Project to Astronomer
=================================

If you have an Astronomer account, pushing code to a Deployment on Astronomer is simple. For deploying instructions, refer to Astronomer documentation: https://www.astronomer.io/docs/astro/deploy-code/

Contact
=======

The Astronomer CLI is maintained with love by the Astronomer team. To report a bug or suggest a change, reach out to our support.

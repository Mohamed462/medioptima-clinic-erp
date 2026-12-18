# MediOptima

Clinic appointment management platform with a Python API and Next.js frontend.

## Run locally

Install Python 3.11+ and Node.js 20+.

- Linux/macOS: `./run.sh`
- Windows: `run.bat`

The frontend runs at http://127.0.0.1:3000 and the API at http://127.0.0.1:8000.

## Configuration

See `.env.example` for environment settings. The application uses a local SQLite database. Use synthetic data for the demo.

## Model training

Training requires a separately supplied CSV at `data/medical_appointments_dataset.csv`. Run `python -m ml.train` to generate model artifacts.

# University of Dundee Timetable ICS Generator

This project provides a web service that converts the University of Dundee's timetable webpage into ICS format calendar files, making it easy for students to import their timetables into various calendar applications.

## Features

- Supports entering student ID to get the corresponding timetable
- Generates standard ICS format calendar files
- Provides a web interface for convenient operation
- Supports calendar application subscription updates

## Requirements

- Python 3.9+ (for direct running)
- Docker and Docker Compose (for containerized running)

## Installation

### Direct Running

1. Activate virtual environment (recommended):
```bash
source ./bin/activate
```

2. Install required dependencies:
```bash
pip install -r requirements.txt
```

## Running the Service

### Method 1: Direct Running

```bash
python app.py
```

The service will start at http://localhost:5002 (default configuration)

### Method 2: Using Docker Compose

```bash
docker-compose up -d
```

The service will start at http://localhost:5002 (default configuration)

## Usage

1. Visit http://localhost:5002
2. Enter your student ID (e.g., 2549907)
3. Click the generate button to get the ICS subscription link
4. Add the link to your calendar application (such as Google Calendar, Outlook, etc.)

## Project Structure

- `app.py`: Main web service file using Flask framework
- `requirements.txt`: List of project dependencies
- `Dockerfile`: Docker build file
- `docker-compose.yml`: Docker Compose configuration file
- `.gitignore`: Git ignore file configuration

## Environment Variables Configuration

The project supports configuration through environment variables:

| Environment Variable | Description | Default Value |
|---------------------|-------------|---------------|
| APP_HOST | Service host address | 0.0.0.0 |
| APP_PORT | Service port number | 5002 |
| APP_DEBUG | Whether to enable debug mode | True (direct running) / False (Docker Compose) |

### Using Environment Variables with Docker Compose

You can set environment variables by creating a `.env` file, for example:

```
APP_PORT=8080
APP_DEBUG=False
```

### Using Environment Variables for Direct Running

```bash
APP_PORT=8080 APP_DEBUG=False python app.py
```

## Notes

- Currently only supports specific timetable formats from the University of Dundee
- In production environments, it is recommended to set APP_DEBUG to False
- When using Docker Compose, it is configured for production environment by default

## License

MIT
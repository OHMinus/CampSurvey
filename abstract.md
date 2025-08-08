# Project Abstract

This document provides a high-level overview of the key Python files in this project and their responsibilities.

## Core Application

### `app.py`
This is the main Flask web application file. It is responsible for:
- Initializing the Flask app and its extensions (like CSRF protection and Session management).
- Defining all the URL routes (e.g., `/`, `/login`, `/staff/portal`).
- Handling incoming web requests, calling the appropriate business logic from the `services` layer, and rendering the HTML templates from the `webroot/` directory.
- The routes in this file are designed to be "thin," containing minimal logic themselves.

## Authentication

### `auth.py`
This file contains authentication-related logic.
- **`staff_required`**: A Flask decorator used to protect routes that should only be accessible by authenticated staff members. It checks the user's session for a valid staff ID.

## Services Layer

The `services/` directory contains the core business logic of the application, separated from the web layer.

### `services/settings_service.py`
This service handles all operations related to application configuration.
- Reading settings from OS environment variables, `.env` files, and `properties.py` defaults.
- Saving settings to a `.env` file, either through manual form submission or file import.
- Generating a downloadable `.env` file for exporting current settings.

### `services/staff_service.py`
This service handles logic for actions initiated by staff members from the portal.
- **`send_all_reminder_mails`**: Triggers the underlying `RosterMailService` to send emails to all participants.

## GCP Integration & Data Models

### `gcp/sheet.py`
This is a large module responsible for all direct interactions with the Google Sheets API via the `gspread` library. It contains several classes that act as data models or services for different sheets:
- `RosterEditor`: Methods for reading and writing to the main roster sheet.
- `SubmittionManager`: Manages the status of user submissions (surveys, applications, etc.).
- `BudgetManager`: Contains logic related to budget calculations.
- `RosterMailService`: Contains the logic for sending mass emails based on roster data.

### `gcp/schoolRoster.py`
This module contains the `SchoolRoster` class, which provides higher-level functionality for creating new roster spreadsheets based on filtered data from the master roster.

## Configuration

### `properties.py`
This file is responsible for loading all configuration variables for the application. It reads from environment variables (`os.getenv`) and provides default values for when they are not set.

## Testing

### `tests/`
This directory contains all the unit tests for the application, written using the `pytest` framework.
- **`tests/test_app.py`**: Contains tests for the Flask web layer (routes). It mocks the service layer to ensure the routes behave correctly.
- **`tests/services/`**: Contains tests for the business logic in the service layer, ensuring the core functionality is correct.
- **`tests/test_school_roster.py`**: Tests the roster creation logic.

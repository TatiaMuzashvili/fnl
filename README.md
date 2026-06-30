# Smart Timetable Generator

Smart Timetable Generator is a PyQt5 desktop application that automatically creates academic timetables using teachers, subject groups, rooms, buildings, student enrollments, teacher availability, and scheduling constraints.

The system supports multiple user roles and generates conflict-free schedules for teachers, students, rooms, and subject groups.

## Main Features

* Login and secure password hashing
* Role-based access
* Admin, Scheduler Manager, Teacher, Student, and Viewer roles
* Teacher management
* Student management
* Building and room management
* Subject management
* Multiple teaching groups for one subject
* Student enrollment in different groups for different subjects
* Teacher availability management
* Automatic timetable generation
* Teacher conflict detection
* Student timetable conflict detection
* Room conflict detection
* Room capacity validation
* Required room-type validation
* Personal Teacher timetable
* Personal Student timetable
* Statistics dashboard
* PDF export
* Georgian text support in PDF
* Faker-generated demo Teachers and Students
* Registration request approval system

## Technologies

* Python
* PyQt5
* SQLite
* Object-Oriented Programming
* QSS
* ReportLab
* Faker

## User Roles

### Admin

Admin can:

* manage users
* approve registration requests
* manage teachers
* manage students
* manage subjects
* manage subject groups
* manage buildings and rooms
* manage student enrollments
* generate timetables
* view statistics
* export timetables

### Scheduler Manager

Scheduler Manager can:

* generate timetables
* view the full timetable
* view statistics
* export the timetable

### Teacher

Teacher can:

* view only the subject groups they teach
* view their personal timetable
* manage unavailable periods
* export their personal timetable

### Student

Student can:

* view only the subject groups in which they are enrolled
* view their personal timetable
* export their personal timetable

### Viewer

Viewer can:

* view the timetable
* view basic statistics
* export the timetable

## Subject Group Structure

One subject can have multiple teaching groups.

Example:

```text
Python
├── Group 1.1 — Teacher A
├── Group 1.2 — Teacher A
├── Group 1.3 — Teacher A
├── Group 2.1 — Teacher B
├── Group 2.2 — Teacher B
└── Group 2.3 — Teacher B
```

Students can be enrolled in different groups for different subjects.

Example:

```text
Python 1.2
Calculus 2.1
Databases 1.3
English 3.2
```

## Scheduling Rules

The scheduler checks that:

1. One teacher cannot teach two lectures at the same time.
2. One student cannot attend two enrolled subject groups at the same time.
3. One room cannot host two lectures at the same time.
4. Room capacity must be large enough for the enrolled students.
5. Room type must match the subject requirement.
6. Teacher unavailable periods must be respected.
7. One subject group cannot be scheduled more than once on the same day.
8. Weekly session limits must be respected.
9. Sunday is not used.
10. Lectures are scheduled from Monday to Saturday.

## Academic Time Slots

Each academic hour lasts 50 minutes, followed by a 10-minute break.

Example lecture block:

```text
09:00–09:50
10:00–10:50
```

Each normal lecture session contains two academic hours.

Available lecture blocks run from:

```text
09:00–10:50
```

to:

```text
19:00–20:50
```

## Project Structure

```text
Smart-Timetable-Generator/
├── main.py
├── database/
├── models/
├── services/
├── ui/
├── styles/
├── assets/
│   └── fonts/
├── requirements.txt
└── README.md
```

## Installation

Create and activate a virtual environment.

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Run the Application

```bash
python main.py
```

## Default Admin Account

```text
Username: admin
Password: admin123
```

Change the password before using the application outside a demonstration environment.

## Demo Data

The application can generate demo Teacher and Student accounts using Faker.

Generated accounts use hashed passwords.

Typical demo passwords:

```text
Teacher: teacher123
Student: student123
```

## PDF Export

The application uses ReportLab to export:

* full timetable
* Teacher personal timetable
* Student personal timetable

A bundled Georgian Unicode font is used so Georgian names display correctly.

## Database

The project uses SQLite.

Main tables include:

* users
* registration_requests
* teachers
* teacher_accounts
* teacher_unavailability
* student_profiles
* subjects
* subject_groups
* student_group_enrollments
* buildings
* rooms
* timetable

## OOP Principles

The project demonstrates:

* inheritance
* encapsulation
* polymorphism
* abstraction
* service classes
* role-based subclasses
* separation of UI, database, models, and business logic

Examples:

* `Admin(User)`
* `SchedulerManager(User)`
* `TeacherUser(User)`
* `StudentUser(User)`
* `ViewerUser(User)`

## Current Limitations

* The scheduler currently uses a Greedy algorithm.
* Large datasets may require a more advanced optimization algorithm.
* Some administrative workflows can be further automated.
* Generated demo passwords should be changed in a real deployment.

## Future Improvements

* OR-Tools CP-SAT optimized scheduler
* Greedy vs optimized timetable comparison
* timetable quality score
* locked timetable entries
* interactive charts
* automated tests
* database backup and restore
* email notifications

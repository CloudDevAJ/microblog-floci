# MicroJournal — Serverless Microblogging Platform

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![AWS](https://img.shields.io/badge/AWS-Serverless-FF9900) ![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)

MicroJournal is a microblogging application built using Python, AWS-style serverless services and a responsive vanilla JavaScript frontend. Users can publish short posts with optional images, follow other profiles, like posts and browse a personalized timeline.

The infrastructure runs locally using Floci and Docker Compose. This project demonstrates cloud service integration without requiring a paid AWS deployment.

## Application preview

![MicroJournal image post](screenshots/frontend-image-post.png)

[View implementation and testing screenshots](screenshots/)

## Architecture

![MicroJournal architecture](docs/architecture.svg)

API Gateway routes REST requests to specialized Lambda functions. DynamoDB stores application data, SQS and SNS handle asynchronous activity events, and S3 stores image attachments. The browser uploads and retrieves images using temporary presigned URLs rather than transferring image files through Lambda.

## Features

- User profiles and demo profile switching.
- Text and image posts with a 280-character text limit.
- Follow, unfollow and like operations with duplicate prevention and user validation.
- Transactional like records and atomic counter updates.
- Personalized timeline using a DynamoDB Global Secondary Index (GSI).
- Asynchronous post, follow and like events through SQS, Lambda and SNS.
- Subscriber queue and reusable Python notification inspection utility.
- Direct S3 uploads using presigned URLs, image previews and file validation.
- Responsive Home, Profile and Connect views built without frontend frameworks.
- Python/Boto3 infrastructure provisioning and Lambda deployment scripts.

## Technology stack

| Technology | Purpose |
|---|---|
| Python 3.12 / Boto3 | Lambda handlers and infrastructure automation |
| API Gateway | REST endpoints and Lambda routing |
| AWS Lambda | User, post, social, timeline, media and notification logic |
| DynamoDB | Profiles, posts, follow relationships and likes |
| SQS / SNS | Activity event processing and delivery to a subscriber queue |
| S3 | Image object storage |
| Docker Compose / Floci | Persistent local AWS emulation |
| HTML / CSS / JavaScript | Responsive browser interface |
| Postman / AWS CLI | API testing and infrastructure inspection |

## Data model

| Table | Partition key | Sort key |
|---|---|---|
| MicroUsers | user_id | — |
| MicroPosts | post_id | — |
| MicroFollows | follower_id | followee_id |
| MicroLikes | post_id | user_id |

`MicroPosts` also has a GSI named `AuthorCreatedIndex` with `author_id` as its partition key and `created_at` as its sort key. This lets the timeline query posts by author rather than scan the entire table. Composite keys uniquely identify follow and like relationships.

## Key workflows

### Personalized timeline

The feed Lambda queries the user's follow relationships, retrieves posts for each followed author and the current user using the GSI, merges the results and returns up to 50 recent posts. This is a simplified fan-out-on-read design.

### Activity notifications

Post and social Lambdas send events to `microblog-notifications`. An SQS event source mapping invokes the notification Lambda, which publishes to `microblog-notification-topic`. SNS delivers events to the `microblog-activity-inbox` subscriber queue for inspection.

### Image attachments

1. The browser requests a temporary upload URL from `POST /media/upload-url`.
2. The media Lambda signs a presigned PUT URL valid for five minutes.
3. The browser uploads the file directly to `microblog-media`.
4. The post Lambda checks the stored object's size and content-type metadata and stores its object key in DynamoDB.
5. Post and timeline responses generate presigned GET URLs valid for one hour.

Supported formats are JPEG, PNG, WebP and GIF, up to 5 MiB. Image binaries are stored in S3, not DynamoDB.

## REST API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/users` | Register a profile |
| GET | `/users/{user_id}` | Retrieve a profile |
| POST | `/posts` | Publish a text or image post |
| GET | `/posts/{post_id}` | Retrieve a post |
| POST | `/users/{user_id}/follow` | Follow a user |
| DELETE | `/users/{user_id}/follow/{followee_id}` | Unfollow a user |
| POST | `/posts/{post_id}/like` | Like a post |
| GET | `/users/{user_id}/timeline` | Retrieve home timeline |
| POST | `/media/upload-url` | Generate an image upload URL |

## Project structure

```text
microblog-floci/
├── app/
│   ├── common.py
│   ├── users.py
│   ├── posts.py
│   ├── social.py
│   ├── feed.py
│   ├── notifications.py
│   └── media.py
├── scripts/
│   ├── create_resources.py
│   ├── configure_notifications.py
│   ├── create_subscriber.py
│   ├── create_media_bucket.py
│   ├── deploy_lambdas.py
│   ├── connect_queue.py
│   ├── configure_api.py
│   └── check_notifications.py
├── events/
├── microblog-frontend/
│   ├── index.html
│   ├── css/styles.css
│   ├── js/app.js
│   └── README.md
├── docs/
├── screenshots/
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Getting started

### Prerequisites

Python 3.12 recommended, Docker Desktop with Compose, AWS CLI, Git and Postman. Run the following PowerShell commands from the cloned repository root. Stop other emulators using port 4566 first.

### 1. Install dependencies

```powershell
py -3 -m venv "$HOME\venvs\microblog"
& "$HOME\venvs\microblog\Scripts\Activate.ps1"
python -m pip install -r requirements.txt
```

A short virtual environment path avoids Windows path-length issues in deeply nested project directories.

### 2. Start Floci and configure local credentials

```powershell
docker compose up -d
docker compose ps
$env:AWS_ACCESS_KEY_ID="test"
$env:AWS_SECRET_ACCESS_KEY="test"
$env:AWS_DEFAULT_REGION="us-east-1"
$env:FLOCI_ENDPOINT="http://localhost:4566"
$env:AWS_ENDPOINT_URL="http://localhost:4566"
$env:AWS_PAGER=""
```

These are dummy credentials for local development only. Lambda containers use `http://floci:4566` for internal service access; browser-facing presigned URLs use `http://localhost:4566`.

### 3. Provision infrastructure and deploy

```powershell
python scripts/create_resources.py
python scripts/configure_notifications.py
python scripts/create_subscriber.py
python scripts/create_media_bucket.py
python scripts/deploy_lambdas.py
python scripts/connect_queue.py
python scripts/configure_api.py
```

Ensure API Gateway OPTIONS preflight methods are configured for the browser-facing routes, including `/media/upload-url`, allowing `GET, POST, DELETE, OPTIONS` and `Content-Type`. Redeploy the `dev` stage after changes. The S3 bucket setup script configures its own CORS rules for the frontend. If API Gateway CORS was configured manually rather than in the deployment script, repeat that configuration for a fresh environment.

### 4. Retrieve the API URL

```powershell
$api_id = aws apigateway get-rest-apis --query "items[?name=='MicroblogAPI'].id | [0]" --output text
$base_url = "http://localhost:4566/restapis/$api_id/dev/_user_request_"
$base_url
```

### 5. Register demo users

Use Postman to send `POST /users` with JSON bodies for Alice and Bob. These IDs are examples, not authenticated accounts.

```json
{"user_id":"u100","username":"alice","display_name":"Alice","bio":"Learning cloud computing"}
```

```json
{"user_id":"u200","username":"bob","display_name":"Bob","bio":"Exploring serverless applications"}
```

For existing users, skip registration and load the existing profiles.

### 6. Start the frontend

In a separate terminal:

```powershell
cd microblog-frontend
py -m http.server 5500
```

Open http://localhost:5500 and paste the API base URL into API settings. Load Alice (`u100`) or Bob (`u200`). Keep Docker and the HTTP server running.

## Demo and testing

1. Load Alice and publish a post with an optional image.
2. Switch to Bob and follow Alice in Connect.
3. Refresh Home and verify Alice's post appears.
4. Like Alice's post and verify the counter increases.
5. Repeat the like to verify duplicate prevention.
6. Unfollow Alice and verify her posts disappear from Bob's timeline.
7. Inspect activity messages in the terminal from the project root:

```powershell
python scripts/check_notifications.py
```

The utility displays received notifications and offers to delete each message after inspection.

Testing includes Postman requests, DynamoDB inspection, notification delivery, presigned upload requests and browser interaction. See the [screenshots folder](screenshots/) for available evidence.

## Challenges and lessons learned

- Designed composite primary keys and a secondary index around application access patterns.
- Used conditional writes and a DynamoDB transaction to prevent duplicate likes and keep counters consistent.
- Separated user-facing API operations from background activity processing.
- Configured local container networking and packaged shared Python code with Lambda handlers.
- Distinguished API Gateway CORS from S3 CORS and internal endpoints from browser-facing URLs.
- Integrated a JavaScript frontend with REST APIs and direct object storage uploads.

## Limitations and future improvements

This is a local educational proof of concept, not a production AWS deployment.

- Demo user selection does not authenticate or authorize requests.
- Timeline queries do not implement complete pagination; GSI reads can be eventually consistent.
- Profile history is limited to the loaded timeline, and user lookup uses IDs.
- The database and SQS writes are separate operations; reliable event publication would require additional design.
- The subscriber is a shared activity inbox, not a per-user notification delivery system.
- Image validation checks stored metadata and size, not binary contents or authenticated ownership. Abandoned uploads may remain in S3.
- Future work could include Cognito authentication, Terraform infrastructure, CI/CD, automated tests, monitoring, object lifecycle policies and deployment to AWS.

## Stop the local environment

```powershell
docker compose down
```

Local service data is retained by the configured persistent storage. Do not commit runtime data, generated deployment packages, virtual environments or local configuration files.

## Project background

Developed as part of my Computer Science studies in Cloud Computing at Sheridan College. The project builds on a course-provided Floci/Boto3 microblogging guide, with additional validation, transactional like counting, notification inspection, frontend navigation and S3 media integration.

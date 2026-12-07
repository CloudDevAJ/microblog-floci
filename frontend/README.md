# MicroJournal frontend

A vanilla HTML/CSS/JavaScript interface for the local Floci microblog API.

1. Start the backend and ensure API Gateway CORS (including OPTIONS) is configured.
2. From this directory, run `py -m http.server 5500`.
3. Open http://localhost:5500 and paste the deployed API base URL into API settings (or edit `API_BASE` in `js/app.js`).
4. Load an existing demo user (`u100` or `u200`), publish a post, follow/unfollow, refresh the timeline and like a post.

The UI uses the existing API routes; it does not implement authentication, user search or per-user notification delivery. The selected user and API URL are stored in browser localStorage. No credentials are needed in the browser. The API has no endpoint to determine whether the active user already liked a post, so the server handles duplicate likes. New timeline data may take a moment to appear in the GSI; refresh if needed.

Home, Profile and Connect are separate views. Profile displays the active user and their own posts from the currently loaded home timeline (up to 50 combined posts). Connect looks up profiles by user ID and supports follow/unfollow. Existing browser API settings are preserved.

## Image attachments (V3)

Requires the deployed `POST /media/upload-url` route, its API Gateway OPTIONS configuration, the `microblog-media` bucket with S3 CORS for localhost:5500, and updated post/feed Lambdas returning `media_url`. Select one JPG, PNG, WebP or GIF (up to 5 MiB). The browser requests a presigned PUT URL, uploads the file directly to S3, and submits the media key with the post. No AWS credentials are stored in the frontend. Text-only and image-only posts are supported. Click a post image to enlarge it; refresh the timeline if a viewing URL expires. Failed requests retain the composer draft for retry. Uploaded but unpublished objects may remain in S3; this demo does not implement orphan cleanup or authenticated ownership.

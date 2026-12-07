// Paste your Floci API Gateway base URL here, or enter it in API settings.
const API_BASE = "http://localhost:4566/restapis/a53f450219/dev/_user_request_";
const $ = (id) => document.getElementById(id);
let base = localStorage.getItem("pulse.api") || API_BASE;
let activeUser = null;
let generation = 0;
let busy = false;
let loadingProfile = false;
let noticeTimer;
let latestPosts = [];
let discoveryGeneration = 0;
const profiles = new Map();
let selectedImage = null;
let previewUrl = null;
let uploadedKey = null;
const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
const IMAGE_TYPES = new Set(["image/jpeg", "image/png", "image/webp", "image/gif"]);

// All API calls go through one helper. GET requests need no JSON header.
async function api(path, method = "GET", body) {
    if (base.includes("YOUR_API_ID"))
        throw new Error("Set your API base URL in API settings first.");
    const options = { method };
    if (body !== undefined) {
        options.headers = { "Content-Type": "application/json" };
        options.body = JSON.stringify(body);
    }
    const res = await fetch(base + path, options);
    const raw = await res.text();
    let data;
    try {
        data = JSON.parse(raw);
    } catch {
        data = {};
    }
    if (!res.ok) throw new Error(data.error || data.message || `Request failed (${res.status})`);
    return data;
}

const enc = encodeURIComponent;
function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
}
function avatar(profile) {
    return element(
        "span",
        (profile.display_name || profile.username || profile.user_id || "?")
            .charAt(0)
            .toUpperCase(),
        "avatar" + (profile.user_id === "u100" ? " teal" : "")
    );
}
function notify(text, error = false) {
    clearTimeout(noticeTimer);
    $("notice").textContent = text;
    $("notice").className = "notice" + (error ? " error" : "");
    $("notice").hidden = false;
    noticeTimer = setTimeout(() => {
        $("notice").hidden = true;
    }, 5500);
}
function status(text, state) {
    $("connection").replaceChildren(element("i"), document.createTextNode(text));
    $("connection").className = "status " + state;
}
function controls() {
    for (const id of ["publish", "follow", "unfollow", "refresh"])
        $(id).disabled = !activeUser || busy || loadingProfile;
    $("publish").disabled =
        !activeUser || busy || loadingProfile || (!$("content").value.trim() && !selectedImage);
    for (const id of ["attachImage", "removeImage", "imageInput", "content"])
        $(id).disabled = !activeUser || busy || loadingProfile;
    for (const button of document.querySelectorAll(".like, .connect-action"))
        button.disabled = !activeUser || busy || loadingProfile;
    for (const button of document.querySelectorAll(
        "#profileForm button, [data-user], #apiForm button"
    ))
        button.disabled = busy || loadingProfile;
}
async function getProfile(id) {
    if (!profiles.has(id)) profiles.set(id, await api(`/users/${enc(id)}`));
    return profiles.get(id);
}
function renderProfile(user) {
    const panel = $("profileDetails");
    panel.replaceChildren(
        avatar(user),
        element("h2", user.display_name || user.username),
        element("p", "@" + user.username + " · " + user.user_id, "muted"),
        element("p", user.bio || "No bio yet.", "bio muted")
    );
    $("welcome").textContent = `Good to see you, ${user.display_name || user.username}.`;
}
async function loadProfile(id) {
    const token = ++generation;
    loadingProfile = true;
    controls();
    status("Connecting…", "");
    try {
        const user = await api(`/users/${enc(id)}`);
        if (token !== generation) return;
        profiles.set(id, user);
        if (activeUser?.user_id !== user.user_id) {
            $("content").value = "";
            clearAttachment();
            updateCounter();
        }
        activeUser = user;
        latestPosts = [];
        renderMyPosts();
        $("userId").value = user.user_id;
        localStorage.setItem("pulse.user", user.user_id);
        renderProfile(user);
        renderFullProfile();
        if (location.hash === "#connect") showDiscovery();
        status("API connected", "online");
        await refreshTimeline(token);
    } catch (error) {
        if (token !== generation) return;
        status("Profile unavailable", "offline");
        notify(error.message, true);
        if (activeUser) $("userId").value = activeUser.user_id;
    } finally {
        if (token === generation) {
            loadingProfile = false;
            controls();
        }
    }
}

// Render user-provided text with textContent, not innerHTML.
async function refreshTimeline(token = generation) {
    if (!activeUser) return;
    const userId = activeUser.user_id;
    $("timeline").setAttribute("aria-busy", "true");
    try {
        const feed = await api(`/users/${enc(userId)}/timeline`);
        const posts = Array.isArray(feed.posts) ? feed.posts : [];
        const authors = [...new Set(posts.map((p) => p.author_id))];
        await Promise.all(
            authors.map(async (id) => {
                try {
                    await getProfile(id);
                } catch {
                    /* Fall back to author ID. */
                }
            })
        );
        if (token !== generation) return;
        latestPosts = posts;
        renderMyPosts();
        const cards = posts.map((post) => {
            const author = profiles.get(post.author_id) || {
                user_id: post.author_id,
                display_name: post.author_id,
            };
            const card = element("article", undefined, "panel post");
            const header = element("div", undefined, "post-header");
            const name = element("div", undefined, "post-author");
            name.append(
                element("strong", author.display_name || author.username || post.author_id),
                element(
                    "span",
                    author.username ? "@" + author.username : post.author_id,
                    "muted tiny"
                )
            );
            const date = new Date(Number(post.created_at) * 1000);
            header.append(
                avatar(author),
                name,
                element(
                    "time",
                    Number.isNaN(date.getTime())
                        ? ""
                        : date.toLocaleString([], {
                              month: "short",
                              day: "numeric",
                              hour: "numeric",
                              minute: "2-digit",
                          }),
                    "post-time"
                )
            );
            const actions = element("div", undefined, "post-actions");
            const like = element("button", `♡  ${Number(post.like_count || 0)} likes`, "like");
            like.type = "button";
            like.setAttribute(
                "aria-label",
                `Like post by ${author.display_name || post.author_id}`
            );
            like.addEventListener("click", () =>
                mutate(async (id) => {
                    await api(`/posts/${enc(post.post_id)}/like`, "POST", {
                        user_id: id,
                    });
                    notify("Post liked.");
                })
            );
            actions.append(like);
            card.append(header);
            if (post.content) card.append(element("p", post.content, "post-content"));
            appendPostImage(card, post);
            card.append(actions);
            return card;
        });
        $("timeline").replaceChildren(
            ...(cards.length
                ? cards
                : [
                      element(
                          "div",
                          "Your timeline is quiet. Publish a post or follow someone to get started.",
                          "panel empty"
                      ),
                  ])
        );
        $("postCount").textContent = `${posts.length} ${posts.length === 1 ? "post" : "posts"}`;
        status("API connected", "online");
        controls();
    } catch (error) {
        if (token === generation) {
            $("timeline").replaceChildren(
                element("div", "Could not load timeline. Refresh to try again.", "panel empty")
            );
            $("postCount").textContent = "";
            notify(error.message, true);
        }
    } finally {
        if (token === generation) $("timeline").setAttribute("aria-busy", "false");
    }
}

// Prevent repeated submissions while an operation is running.
async function mutate(operation) {
    if (!activeUser || busy || loadingProfile) return;
    busy = true;
    controls();
    try {
        await operation(activeUser.user_id);
        await refreshTimeline();
    } catch (error) {
        notify(error.message, true);
    } finally {
        busy = false;
        controls();
    }
}
function updateCounter() {
    const length = $("content").value.length;
    $("counter").textContent = `${length} / 280`;
    $("counter").classList.toggle("warn", length >= 260);
    controls();
}
$("content").addEventListener("input", updateCounter);
$("profileForm").addEventListener("submit", (e) => {
    e.preventDefault();
    if (!busy && !loadingProfile) loadProfile($("userId").value.trim());
});
for (const button of document.querySelectorAll("[data-user]"))
    button.addEventListener("click", () => {
        if (!busy && !loadingProfile) loadProfile(button.dataset.user);
    });
for (const button of document.querySelectorAll("[data-target]"))
    button.addEventListener("click", () => {
        $("followId").value = button.dataset.target;
    });
$("refresh").addEventListener("click", () => mutate(async () => {}));
// Attach a local image; nothing is uploaded until Publish is clicked.
function clearAttachment() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
    selectedImage = null;
    uploadedKey = null;
    $("imageInput").value = "";
    $("previewImage").removeAttribute("src");
    $("attachmentPreview").hidden = true;
    $("fileDetails").textContent = "";
    controls();
}
$("attachImage").addEventListener("click", () => $("imageInput").click());
$("removeImage").addEventListener("click", clearAttachment);
$("imageInput").addEventListener("change", () => {
    const file = $("imageInput").files[0];
    if (!file) return;
    if (!IMAGE_TYPES.has(file.type) || file.size <= 0 || file.size > MAX_IMAGE_BYTES) {
        $("imageInput").value = "";
        return notify("Choose a JPG, PNG, WebP or GIF image up to 5 MB.", true);
    }
    clearAttachment();
    selectedImage = file;
    previewUrl = URL.createObjectURL(file);
    $("previewImage").src = previewUrl;
    $("fileDetails").textContent = `${file.name} · ${Math.ceil(file.size / 1024)} KB`;
    $("attachmentPreview").hidden = false;
    controls();
});
function uploadStatus(label, percent) {
    $("uploadStatus").hidden = false;
    $("uploadLabel").textContent = label;
    if (percent === undefined) $("uploadProgress").removeAttribute("value");
    else $("uploadProgress").value = percent;
}
// XMLHttpRequest exposes upload progress; the signed PUT needs no AWS credentials.
function putImage(url, file) {
    return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("PUT", url);
        xhr.setRequestHeader("Content-Type", file.type);
        xhr.timeout = 120000;
        xhr.upload.onprogress = (event) => {
            if (event.lengthComputable)
                uploadStatus("Uploading image…", Math.round((event.loaded / event.total) * 100));
        };
        xhr.onload = () =>
            xhr.status >= 200 && xhr.status < 300
                ? resolve()
                : reject(new Error(`S3 upload failed (${xhr.status}).`));
        xhr.onerror = () =>
            reject(new Error("Image upload failed. Check S3 CORS and Floci connectivity."));
        xhr.ontimeout = () => reject(new Error("Image upload timed out."));
        xhr.onabort = () => reject(new Error("Image upload cancelled."));
        xhr.send(file);
    });
}
function appendPostImage(card, post) {
    if (!post.media_url) return;
    let url;
    try {
        url = new URL(post.media_url);
        if (!["http:", "https:"].includes(url.protocol)) return;
    } catch {
        return;
    }
    const button = element("button", undefined, "post-image-button");
    button.type = "button";
    button.setAttribute("aria-label", "Enlarge post image");
    const image = element("img", undefined, "post-image");
    image.alt = "Image attached to post";
    image.loading = "lazy";
    image.src = url.href;
    image.addEventListener("error", () =>
        button.replaceWith(
            element(
                "p",
                "Image unavailable. Refresh the timeline to renew its viewing URL.",
                "muted tiny"
            )
        )
    );
    button.append(image);
    button.addEventListener("click", () => {
        $("viewerImage").src = url.href;
        $("imageViewer").showModal();
    });
    card.append(button);
}
$("closeViewer").addEventListener("click", () => $("imageViewer").close());
$("imageViewer").addEventListener("click", (e) => {
    if (e.target === $("imageViewer")) $("imageViewer").close();
});
$("imageViewer").addEventListener("close", () => $("viewerImage").removeAttribute("src"));
$("composer").addEventListener("submit", (e) => {
    e.preventDefault();
    const content = $("content").value.trim();
    if ((!content && !selectedImage) || content.length > 280)
        return notify("Add text (up to 280 characters) or an image.", true);
    mutate(async (id) => {
        try {
            const body = { author_id: id, content };
            if (selectedImage) {
                // Reuse an uploaded object when retrying a failed post request.
                if (!uploadedKey) {
                    uploadStatus("Preparing secure upload…");
                    const signed = await api("/media/upload-url", "POST", {
                        content_type: selectedImage.type,
                        file_size: selectedImage.size,
                    });
                    if (!signed.upload_url || !signed.media_key)
                        throw new Error("Upload URL response is incomplete.");
                    uploadStatus("Uploading image…", 0);
                    await putImage(signed.upload_url, selectedImage);
                    uploadedKey = signed.media_key;
                }
                body.media_key = uploadedKey;
            }
            uploadStatus("Publishing post…");
            await api("/posts", "POST", body);
            $("content").value = "";
            clearAttachment();
            updateCounter();
            notify("Post published.");
        } finally {
            $("uploadStatus").hidden = true;
        }
    });
});
$("followForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const target = $("followId").value.trim();
    if (!target || target === activeUser?.user_id) return notify("Enter another user's ID.", true);
    mutate(async (id) => {
        await api(`/users/${enc(id)}/follow`, "POST", { followee_id: target });
        notify(`Now following ${target}.`);
    });
});
$("unfollow").addEventListener("click", () => {
    const target = $("followId").value.trim();
    if (!target) return notify("Enter a user ID to unfollow.", true);
    mutate(async (id) => {
        await api(`/users/${enc(id)}/follow/${enc(target)}`, "DELETE");
        notify(`Unfollowed ${target}.`);
    });
});
$("apiForm").addEventListener("submit", (e) => {
    e.preventDefault();
    if (busy || loadingProfile) return;
    const candidate = $("apiUrl").value.trim().replace(/\/+$/, "");
    try {
        const url = new URL(candidate);
        if (!["http:", "https:"].includes(url.protocol) || url.search || url.hash)
            throw new Error();
    } catch {
        return notify("Enter a valid HTTP API base URL without a query or fragment.", true);
    }
    clearAttachment();
    base = candidate;
    localStorage.setItem("pulse.api", base);
    profiles.clear();
    activeUser = null;
    latestPosts = [];
    renderFullProfile();
    renderMyPosts();
    $("profileDetails").replaceChildren(element("p", "Load a demo account.", "muted"));
    $("timeline").replaceChildren(element("div", "Connecting to your API…", "panel empty"));
    $("postCount").textContent = "";
    loadProfile($("userId").value.trim());
});
// Navigation switches the central view instead of scrolling to sidebar panels.
function showView() {
    const requested = location.hash.slice(1);
    const view = ["home", "profile", "connect"].includes(requested) ? requested : "home";
    for (const name of ["home", "profile", "connect"]) $(name).hidden = name !== view;
    for (const link of document.querySelectorAll("[data-view]")) {
        if (link.dataset.view === view) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    }
    if (view === "profile") {
        renderFullProfile();
        renderMyPosts();
    }
    if (view === "connect") showDiscovery();
}
function renderFullProfile() {
    const panel = $("fullProfile");
    if (!activeUser) {
        panel.replaceChildren(element("p", "Load a demo account using the sidebar.", "muted"));
        return;
    }
    const user = activeUser;
    panel.replaceChildren(
        avatar(user),
        element("h2", user.display_name || user.username),
        element("p", "@" + user.username + " · " + user.user_id, "muted"),
        element("p", user.bio || "No bio yet.", "bio muted")
    );
}
function renderMyPosts() {
    const posts = latestPosts.filter((post) => post.author_id === activeUser?.user_id);
    $("myPostCount").textContent = `${posts.length} shown`;
    $("myPosts").replaceChildren(
        ...(posts.length
            ? posts.map((post) => {
                  const card = element("article", undefined, "panel post");
                  const date = new Date(Number(post.created_at) * 1000);
                  card.append(
                      element(
                          "time",
                          Number.isNaN(date.getTime()) ? "" : date.toLocaleString(),
                          "muted tiny"
                      )
                  );
                  if (post.content) card.append(element("p", post.content, "post-content"));
                  appendPostImage(card, post);
                  card.append(element("p", `♡ ${Number(post.like_count || 0)} likes`, "muted"));
                  return card;
              })
            : [element("div", "No personal posts in the loaded timeline yet.", "panel empty")])
    );
}
async function showDiscovery(searchId) {
    const token = ++discoveryGeneration;
    const panel = $("discoverResults");
    panel.replaceChildren(element("div", "Loading profiles…", "panel empty"));
    const ids = searchId ? [searchId] : ["u100", "u200"].filter((id) => id !== activeUser?.user_id);
    const cards = await Promise.all(
        ids.map(async (id) => {
            try {
                const user = await getProfile(id);
                const card = element("article", undefined, "panel discover-card");
                const head = element("div", undefined, "post-header");
                const name = element("div", undefined, "post-author");
                name.append(
                    element("strong", user.display_name || user.username),
                    element("p", "@" + user.username + " · " + id, "muted tiny")
                );
                head.append(avatar(user), name);
                card.append(head, element("p", user.bio || "No bio yet.", "muted"));
                if (id !== activeUser?.user_id) {
                    const actions = element("div", undefined, "actions");
                    for (const follow of [true, false]) {
                        const button = element(
                            "button",
                            follow ? "Follow" : "Unfollow",
                            "connect-action" + (follow ? "" : " secondary")
                        );
                        button.type = "button";
                        button.addEventListener("click", () =>
                            mutate(async (actor) => {
                                if (follow)
                                    await api(`/users/${enc(actor)}/follow`, "POST", {
                                        followee_id: id,
                                    });
                                else await api(`/users/${enc(actor)}/follow/${enc(id)}`, "DELETE");
                                notify(
                                    `${follow ? "Now following" : "Unfollowed"} ${user.display_name || id}.`
                                );
                            })
                        );
                        actions.append(button);
                    }
                    card.append(actions);
                }
                return card;
            } catch (error) {
                return element("div", `${id}: ${error.message}`, "panel empty");
            }
        })
    );
    if (token !== discoveryGeneration) return;
    panel.replaceChildren(...cards);
    controls();
}
$("discoverForm").addEventListener("submit", (event) => {
    event.preventDefault();
    const id = $("discoverId").value.trim();
    if (id) showDiscovery(id);
});
window.addEventListener("hashchange", showView);
showView();
$("apiUrl").value = base;
$("userId").value = localStorage.getItem("pulse.user") || "u200";
controls();
if (!base.includes("YOUR_API_ID")) loadProfile($("userId").value);
else document.querySelector("details").open = true;

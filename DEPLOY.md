# Run ACW Identity

For a quick local demo, use the launcher. For a hosted simulator, upload the original ZIP as a Dokploy Application. To test an actual sandbox wallet, see the [separate verifier setup](eudi/README.md) and [required credentials](VERIFIER.md).

The default provider uses synthetic data. Use a test domain and keep access limited to your team. A successful simulation is never proof of a real person's identity.

## Local on macOS or Linux

1. Extract the ZIP into its own private, writable folder. Keep the original ZIP unchanged for Dokploy.
2. Start Docker Desktop with Compose v2 or install Python 3.12 with `venv` and `pip`. The first run downloads dependencies. For Docker, use a current engine (28 or later).
3. Open Terminal in the extracted folder and run the following command. You can also double-click `Start.command` on macOS if executable scripts are allowed.

```bash
bash Start.command
```

Open [the console](http://127.0.0.1:8000) if it doesn't open automatically. Use the operator password printed in the terminal. The same password is kept in `.local/operator-password` with owner-only permissions. Keep it private. Avoid screen sharing that terminal. Use `ACW_NO_OPEN=1 bash Start.command` for a headless launch.

| Local runtime | Stop | Persistent state |
| --- | --- | --- |
| Local Docker, preferred when running | `bash Start.command --stop` in the same folder | Named Docker volume `acw-identity-local_identity-data` |
| Python virtual environment | Control-C in the running terminal | `data/` in this folder |

The launcher remembers the runtime in `.local/runtime`. Select one manually with `bash Start.command --docker` or `bash Start.command --python`. They use separate databases and both require port 8000, so stop the other runtime first. For Linux with a separate `venv` package, install the package matching your Python version. A failed Docker launch often means the engine is stopped or a remote Docker context is selected. The launcher accepts only local Unix sockets.

The launcher always uses the simulator on IPv4 loopback, with outgoing notifications and screening disabled. It doesn't load a project `.env`. To rotate a local password, stop the app, move the private password file outside the project and run the launcher again. Existing session links may no longer work.

## Dokploy via ZIP

This route uses one **Application** and the supplied Dockerfile. The root Compose file is for a workstation. No Git integration or Dokploy API key is needed for the ZIP route.

1. Point the DNS for `kyc-dev.d0mains.xyz` at your Dokploy proxy. Use your actual staging hostname throughout if different. Check the hostname is unused. Restrict ingress to approved testers with your VPN or proxy rules. Keep the management panel private.
2. In your test project create an **Application** called `acw-identity-dev`. Choose **Dockerfile** as build type. Set Dockerfile path to `Dockerfile` and build context to `.` at the archive root. Leave build stage, custom command and arguments blank.
3. Under **Advanced → Volumes/Mounts**, add a new **Volume Mount** named `acw-identity-dev-data` at `/data`. Use a single replica, a single worker, and stop-first updates. In a multi-node deployment pin this replica to the volume's node. The image runs as UID/GID 10001. A pre-existing bind mount must be writable by that account.
4. Generate a fresh password with `openssl rand -hex 32` on your own computer. Store it in your password manager. In **Environment**, paste the following settings and fill in the blank password. Leave build arguments empty and disable writing runtime variables into the build context.

```dotenv
ACW_ADMIN_PASSWORD=
ACW_BASE_URL=https://kyc-dev.d0mains.xyz
ACW_DATA_DIR=/data
ACW_PROVIDER=simulator
```

5. Under **Domains**, add host `kyc-dev.d0mains.xyz`, path `/`, container port `8000`, HTTPS on, and your certificate resolver (e.g. Let's Encrypt). Use HTTPS at the proxy and HTTP to the internal container. Preserve the Host and Origin headers. Redirect HTTP to HTTPS. Leave **Advanced → Ports** empty.
6. In the application provider settings use **Drop ZIP**. Upload the original archive with `Dockerfile` and `main.py` at its root. The upload can trigger deployment immediately. If using a private Git provider instead, select the same repository root and click **Deploy**. Never zip the working directory after running it locally, as it now contains credentials and state.
7. Watch the build and runtime logs. From an allowed client check the following endpoint. A healthy app returns HTTP 200.

```bash
curl -fsS https://kyc-dev.d0mains.xyz/healthz
```

Open the root URL, sign in, create a simulation with an opaque reference like `demo-001`, open the generated link and complete the test flow. Check the session status in the console. Restart the service and verify that session metadata remains. Claims are held temporarily in memory. Restarting clears those values and cancels in-progress external verifier transactions.

## Operations

- Keep runtime secrets out of the image, repository, chat, logs and URL parameters. Use distinct random values per environment. Limit access to Docker and the Dokploy project, as administrators can inspect runtime variables.
- The proxy should preserve the configured public origin, avoid caching API responses and restrict log collection. The container suppresses Uvicorn access logs. Apply request limits at the edge, including a login rate limit. Keep the private verifier and the console behind appropriate network controls.
- `/data` holds SQLite state and its journal files. Use local disk. For a consistent volume backup, stop the service first and copy the whole volume. Retain the same volume and hostname on upgrades. Avoid overlapping workers and replicas.
- An empty or invalid secret prevents startup. A proxy 502 usually warrants checking the container health, internal port and mount ownership. If login fails after a redirect, compare the browser's exact scheme, hostname and port with `ACW_BASE_URL`. Use the root origin with no path or trailing slash.
- Review [VERIFIER.md](VERIFIER.md) before choosing `eudi_sandbox`. A separate configured verifier and test credentials are required. There is no live KYC mode. Read [HOOKS.md](HOOKS.md) and [REVIEW.md](REVIEW.md) before enabling any external data flow.

Official references include [Dokploy providers](https://docs.dokploy.com/docs/core/providers), [volumes and advanced settings](https://docs.dokploy.com/docs/core/applications/advanced), [domain routing](https://docs.dokploy.com/docs/core/domains/others), and [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/).

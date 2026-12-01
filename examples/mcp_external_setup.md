# External MCP setup and live-demo capture

The server uses stdio. Configure the MCP host to launch it; do not start a second server in a terminal while the host is connected.

## Windows configuration files

- **Claude Desktop:** `%APPDATA%\Claude\claude_desktop_config.json` (on this machine: `C:\Users\Nazar\AppData\Roaming\Claude\claude_desktop_config.json`). The Developer settings page also offers **Edit Config**.
- **Cursor project config:** `<repository>\.cursor\mcp.json`, here `C:\Users\Nazar\Projects\politech-radar-r\.cursor\mcp.json`.
- **Cursor global config:** `%USERPROFILE%\.cursor\mcp.json`.

The documented stdio configuration fields use a command and arguments; neither host's published examples list a `cwd` property. The following Windows configuration starts the repository's `.venv` Python, changes the child process working directory to the repository root, and then runs `mcp_server`. Use it as the JSON value in either file:

```json
{
  "mcpServers": {
    "politech-radar-r": {
      "command": "C:\\Users\\Nazar\\Projects\\politech-radar-r\\.venv\\Scripts\\python.exe",
      "args": [
        "-c",
        "import os, runpy; os.chdir(r'C:\\Users\\Nazar\\Projects\\politech-radar-r'); runpy.run_module('mcp_server', run_name='__main__')"
      ]
    }
  }
}
```

For MCP clients whose launch API explicitly supports a process `cwd`, the equivalent direct launch is:

```text
command = C:\Users\Nazar\Projects\politech-radar-r\.venv\Scripts\python.exe
args    = -m mcp_server
cwd     = C:\Users\Nazar\Projects\politech-radar-r
```

The direct launch with `cwd` and the JSON bootstrap above were both tested from `%TEMP%`, outside the repository. The app-style bootstrap sets `cwd` inside the Python child, so it does not depend on the MCP host's initial working directory.

After saving the config, fully restart Claude Desktop or reload/restart Cursor's MCP connection. Confirm the `politech-radar-r` server exposes all six tools:

```text
fetch_newsagent
ingest_aisberg
inspect_media
search_registry
search_repository
verify_claim
```

The current Cursor MCP documentation URL is [cursor.com/docs/mcp](https://cursor.com/docs/mcp); the project/global config locations and JSON field list can change between client versions. Claude Desktop's local-server guide documents the Windows config path at [modelcontextprotocol.io](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

## Verified launch result

The real MCP client session was launched with its own working directory set to `%TEMP%`; the server bootstrap used the repository root. It listed six tools and completed calls with these results:

| Tool/call | Observed result |
|---|---|
| `verify_claim` on an aggregate-report statement | `verdict=unverified`, `confidence=null`, 3 context records |
| `search_repository` on a report term | `status=searched`, 3 matches |
| `ingest_aisberg` on the local Aisberg sample with `max_records=40` | `status=partial`, `record_count=40` (intentional limit) |
| `fetch_newsagent` without local file or key | `status=not_configured` |
| `search_registry` exact entity name | `status=unverified`, `match_count=1` |
| `search_registry` partial name | `status=unverified`, `match_count=5` |
| `search_registry` query `Укрзалізниця` | `status=no_match`, `match_count=0` in the local 148-row sample |
| `inspect_media` with an absent local path | `status=unavailable`, `authenticity_status=unverified` |

These are real tool responses. The `partial` ingestion and `unavailable` media results are expected for the deliberately limited/missing inputs; they do not mean the tools failed to connect.

## Screenshot/GIF checklist

1. Save the JSON in the correct client config file and restart/reload the client. In the MCP tools/connectors panel, confirm all six tools are listed.
2. Open a new chat. Use this prompt to show an actual local registry call and its limitations:

   > Call `search_registry` with query `ДЕРЖАВНЕ ПІДПРИЄМСТВО "АРХІТЕКТУРНО-БУДІВЕЛЬНИЙ ІНЖИНІРИНГ"`, path `C:\Users\Nazar\Projects\politech-radar-r\data\data_gov_enterprises_sample.csv`, and field_map `{"name":"Повне найменування","entity_type":"Організаційна форма cуб'єкта господарювання (зокрема державні підприємства - ДП, господарські товариства з КПД >50% - ГТ)"}`. Show the complete structured response, including `status`, `source_status`, `match_count`, `matches`, and `limitations`. Do not describe the match as proof of current registration.

3. Use a second prompt to show the claim-analysis response shape:

   > Call `verify_claim` for: “The report contains aggregate phrase 'труха україна' with count 25.” Show `claim`, `verdict`, `confidence`, `evidence`, and `limitations`. Explain that an aggregate report match is contextual, not independent fact-checking.

4. Expand the tool-call and response panels so the screenshot/GIF shows the selected tool, structured result, and limitations. Avoid showing unrelated personal information or credentials.
5. When finished, disable the server in the client or quit/restart the client fully; the MCP host owns and stops its stdio child process. If you started a server manually for a separate test, stop that terminal process with `Ctrl+C`.

## Sources

- [data.gov.ua registry demo and local query results](demo_registry_ua.md)
- [Claude Desktop local MCP configuration guide](https://modelcontextprotocol.io/docs/develop/connect-local-servers)
- [Cursor MCP configuration documentation](https://cursor.com/docs/mcp)

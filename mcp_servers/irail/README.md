# iRail MCP server (#46)

Real Belgian train connections (NMBS/SNCB) from the free, keyless [iRail API](https://docs.irail.be), for the trip to an interview.

| Tool | What |
| --- | --- |
| `get_connections(from_station, to_station, date, time, timesel="arrival")` | Up to six connections: times, platforms, duration, transfers, train, delay, canceled |
| `plan_interview_trip(from_station, to_station, date, interview_time)` | The latest train that arrives at least 20 minutes early, and the one before it as a backup |

Every call sends `User-Agent: intern-agent/0.1 (howest school project)`, waits at least a third of a second after the previous call (iRail allows 3 per second) and times out after 10 s. If iRail does not answer, the tool fails with a clear message and gives no times. Station names in the result are the official ones (Gent-Sint-Pieters).

```bash
python mcp_servers/irail/server.py        # Streamable HTTP on http://127.0.0.1:8103/mcp
```

The API calls it from `POST /prepare/trip`; the Prepare screen shows the result. Tests use a recorded iRail answer (`backend/tests/fixtures/irail_kortrijk_gent.json`, Kortrijk → Gent-Sint-Pieters, 26 Nov 2026), no network.

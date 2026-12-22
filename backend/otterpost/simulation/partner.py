"""Internal last-mile HTTP fixture. Its database login can only read the simulated feed."""

import os
from uuid import UUID

import psycopg
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime

app = FastAPI()


@app.get("/tracking/{workspace}/{shipment}")
def tracking(workspace: UUID, shipment: UUID, after: int, as_of: AwareDatetime) -> Response:
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        row = db.execute(
            """SELECT revision,scan,offline,available_at FROM otterpost.partner_feed
               WHERE workspace_id=%s AND shipment_id=%s""",
            (workspace, shipment),
        ).fetchone()
    if row and row[2]:
        raise HTTPException(503, "Tracking unavailable.")
    if not row or row[0] <= after or (row[3] and row[3] > as_of):
        return Response(status_code=204)
    return JSONResponse({"cursor": row[0], "scan": row[1]})

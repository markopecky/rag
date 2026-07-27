# Contracts: Test Runs API

## POST /api/test-runs
Creates a new test run from a configuration payload.

### Request Body
```json
{
  "configurationId": "string",
  "files": ["file-id-1"],
  "model": "gemini-2.0-flash",
  "database": "faiss"
}
```

### Response
```json
{
  "runId": "string",
  "status": "queued",
  "message": "Test run started"
}
```

## GET /api/test-runs/{runId}
Returns the current status and results for a previously started test run.

### Response
```json
{
  "runId": "string",
  "status": "completed",
  "resultSummary": "string",
  "errorMessage": null,
  "metrics": {}
}
```

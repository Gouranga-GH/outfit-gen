## Outfit Recommender on AWS Lambda (Bedrock Llama 3.1 8B + API Gateway + S3)

This function suggests clothing based on current weather, mood, and gender. Weather is fetched from the free Open‑Meteo API. Model inference runs on AWS Bedrock using `meta.llama3-1-8b-instruct-v1:0`. Requests and responses are optionally persisted to S3.

### Architecture
- Lambda (`python3.10`): handler in `app/handlers/recommend_handler.py`
- Bedrock Runtime: Llama 3.1 8B Instruct (`meta.llama3-1-8b-instruct-v1:0`)
- API Gateway: HTTP API exposing `POST /recommend`
- S3: stores JSON logs of inputs/outputs (optional, set `S3_BUCKET`)
- Lambda Layer: external libraries (`requests`, `pydantic`, `tenacity`)

### Request shape
```json
{
  "mood": "adventurous",
  "gender": "male",
  "location": { "city": "London" }
  // or: "location": { "latitude": 51.5, "longitude": -0.12 }
}
```

### Response shape (example)
```json
{
  "inputs": { ... },
  "resolved": {
    "weather_text": "Partly cloudy, Temp 24°C, Feels 25°C, Wind 8 km/h",
    "weather": { ... }
  },
  "suggestion": { "model_output_text": "... outfit ideas ..." },
  "s3_key": "outfits/year=2025/month=08/day=11/20250811T101010Z_abc123.json"
}
```

### Environment variables
- `S3_BUCKET`: S3 bucket to store JSON records (optional)
- `BEDROCK_MODEL_ID`: defaults to `meta.llama3-1-8b-instruct-v1:0`
- `AWS_REGION`/`AWS_DEFAULT_REGION`: defaults to `us-east-1`
- `ALLOWED_ORIGINS`: CORS allowlist (default `*`)

### Build the Lambda layer (local zip) and add via AWS Console
- Create the layer zip locally on Windows (includes mandatory boto3/botocore pinned in `requirements-layer.txt`):
```powershell
cd Outfit-Gen
mkdir layer; cd layer
mkdir python
pip install -r ..\requirements-layer.txt -t python
Compress-Archive -Path python -DestinationPath python-libs.zip -Force
```
- In AWS Console → Lambda → Layers → Create layer:
  - Name: `python-libs`
  - Upload: `python-libs.zip`
  - Compatible runtimes: Python 3.10
  - Create

### Package the function code (local zip)
```powershell
cd ..  # back to Outfit-Gen
Compress-Archive -Path app,lambda_function.py -DestinationPath function.zip -Force
```

### Create the Lambda function (AWS Console)
1) IAM role (temporary simplified setup): In IAM → Roles → Create role → Use case: Lambda → Next → Attach policy:
   - `AdministratorAccess` (temporary for initial bring‑up and debugging; remove later and apply least‑privilege as noted below)
   - Create role and note the role name.
2) Lambda: Console → Lambda → Create function → Author from scratch:
   - Name: `outfit-recommender`
   - Runtime: Python 3.10
   - Architecture: x86_64
   - Execution role: Use existing role (select the role you created)
   - Create function
3) Upload code: In the function → Code tab → Upload from → .zip file → choose `function.zip` → Save/Deploy.
4) Handler and settings: Configuration → General configuration:
   - Handler: `lambda_function.handler`
   - Memory: 512 MB (adjust as needed)
   - Timeout: 30 seconds (adjust as needed)
5) Environment variables: Configuration → Environment variables:
   - `S3_BUCKET` = your-bucket-name (optional)
   - `BEDROCK_MODEL_ID` = `meta.llama3-1-8b-instruct-v1:0`
   - `BEDROCK_USE_CONVERSE` = `true` or `false` (true if you have an inference profile; false to use invoke_model)
   - `BEDROCK_INFERENCE_PROFILE_ARN` = `<optional ARN>` (set when using Converse with a profile)
   - `ALLOWED_ORIGINS` = `*` (or your site origin)
6) Attach the layer: Configuration → Layers → Add a layer → Select `python-libs` you created → Add.

### Update code later (AWS Console)
1) Rebuild the zip locally if you changed code:
```powershell
Compress-Archive -Path app,lambda_function.py -DestinationPath function.zip -Force
```
2) In Lambda Console → your function → Code → Upload from → .zip file → select new `function.zip` → Save/Deploy.

### Create HTTP API and integrate Lambda (AWS Console)
1) API Gateway → Create API → HTTP API → Build
   - Name: `OutfitAPI`
   - Integrations: Add integration → Lambda → choose `outfit-recommender`
   - Routes: Add route → Method: POST, Path: `/recommend` → Attach the Lambda integration
   - CORS: Enable CORS (allow `POST`, `OPTIONS`; origins: your site or `*` for testing)
   - Deploy: Create/confirm a default stage (e.g., `$default`)
2) Permissions: API Gateway will prompt to add invoke permission to the Lambda; accept.
3) Copy your API endpoint from the API details page.

Call the API:
```bash
curl -X POST "$API_ENDPOINT/recommend" \
  -H "Content-Type: application/json" \
  -d '{"mood":"adventurous","gender":"male","location":{"city":"Mumbai"}}'
```

![](screenshots/outfit_rec_1.png)

![](screenshots/outfit_rec_2.png)

[Outputs (API and Lambda tests)](outputs/)



### Bedrock model access
In the AWS Console, open Bedrock → Model access → Request access to `Meta Llama 3.1 8B Instruct`. The function will fail if access is not granted.

### Note on boto3 version
- The layer includes mandatory pins `boto3==1.39.15` and `botocore==1.39.15` to ensure full Bedrock support, including Converse where available.
- The function automatically falls back to `invoke_model` if `converse` isn’t present at runtime.



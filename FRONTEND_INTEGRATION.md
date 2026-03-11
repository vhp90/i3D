# Frontend Integration Guide

This document is the handoff for the frontend team.

It explains:

- what the backend does
- which endpoints to call
- which parameters the frontend can control
- which parameters are backend-only
- request and response formats
- validation rules
- polling flow
- error handling
- frontend UX recommendations

The backend is a FastAPI service that runs:

`Text prompt -> Z-Image-Turbo -> preprocessing -> TRELLIS.2 -> GLB`

or:

`Uploaded image -> preprocessing -> TRELLIS.2 -> GLB`

The frontend must treat it as an asynchronous job API.

## 1. Base URL

The frontend must use a single environment variable:

`API_BASE_URL`

Examples:

- local backend: `http://localhost:8000`
- Lightning deployment: `https://<deployment-url>`
- Colab fallback: `https://<ngrok-or-public-url>`

Do not hardcode provider-specific URLs in frontend code.

## 2. Endpoint Summary

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/health` | Service readiness and runtime mode |
| POST | `/generate/image-to-3d` | Upload an image and create a 3D generation job |
| POST | `/generate/text-to-image-to-3d` | Generate a 2D image with Z-Image-Turbo, then create a 3D generation job |
| GET | `/result/{job_id}` | Poll job status and retrieve metadata/artifact URLs |
| GET | `/result/{job_id}/glb` | Download the generated GLB |
| GET | `/result/{job_id}/preview-image` | Download the exact image that was passed into TRELLIS |

Notes:

- `/` also mirrors the health response, but the frontend should use `/health`.
- The backend is single-worker and single-GPU by design.
- Requests are queued. Generation is not immediate.

## 3. Health Endpoint

### Request

`GET /health`

### Response

```json
{
  "status": "ok",
  "gpu_available": true,
  "models_loaded": true,
  "queue_depth": 0,
  "service_commit": "9c4f7a02095afbfac20d75a8e15fd74aa43553bb",
  "gpu_total_vram_gb": 24.0,
  "resolved_low_vram": true,
  "resolved_zimage_keep_on_gpu": false,
  "startup_error": null
}
```

Frontend usage:

- call this once on app load
- block generation UI if `status != "ok"`
- display `startup_error` if present
- optionally show runtime mode:
  - `resolved_low_vram=true`
  - `resolved_zimage_keep_on_gpu=false`

## 4. Generation Flow

The frontend flow should always be:

1. submit generation request
2. receive `job_id`
3. poll `GET /result/{job_id}`
4. stop polling when status is `succeeded` or `failed`
5. if `succeeded`, use returned artifact URLs

Recommended polling interval:

- every 2 to 3 seconds

## 5. Image-to-3D Endpoint

### Route

`POST /generate/image-to-3d`

### Content Type

`multipart/form-data`

### Required field

- `image`: uploaded image file

### Form fields

All values other than the file are standard form fields.

For booleans in `FormData`, send `"true"` or `"false"` as strings.

| Field | Type | Default | Allowed / Notes |
| --- | --- | --- | --- |
| `seed` | integer | `0` | `0` to `2147483647` |
| `randomize_seed` | boolean | `true` | if `true`, backend replaces `seed` |
| `preprocess_image` | boolean | `true` | local background removal + crop + normalization |
| `resolution` | string | `"1024"` | `"512"`, `"1024"`, `"1536"` |
| `decimation_target` | integer | `150000` | `50000` to `500000` |
| `texture_size` | integer | `1024` | `512` to `4096`, multiple of `512` |
| `ss_guidance_strength` | number | `7.5` | `1.0` to `10.0` |
| `ss_guidance_rescale` | number | `0.7` | `0.0` to `1.0` |
| `ss_sampling_steps` | integer | `12` | `1` to `50` |
| `ss_rescale_t` | number | `5.0` | `1.0` to `6.0` |
| `shape_guidance` | number | `7.5` | `1.0` to `10.0` |
| `shape_rescale` | number | `0.5` | `0.0` to `1.0` |
| `shape_steps` | integer | `12` | `1` to `50` |
| `shape_rescale_t` | number | `3.0` | `1.0` to `6.0` |
| `tex_guidance` | number | `1.0` | `0.0` to `10.0` |
| `tex_rescale` | number | `0.0` | `0.0` to `1.0` |
| `tex_steps` | integer | `12` | `1` to `50` |
| `tex_rescale_t` | number | `3.0` | `1.0` to `6.0` |
| `remesh` | boolean | `true` | backend may auto-fallback to `false` on failure |
| `remesh_band` | integer | `1` | `0` to `16` |
| `remesh_project` | integer | `0` | `0` to `16` |

### Example

```ts
const formData = new FormData();
formData.append("image", file);
formData.append("seed", "0");
formData.append("randomize_seed", "true");
formData.append("preprocess_image", "true");
formData.append("resolution", "1024");
formData.append("decimation_target", "150000");
formData.append("texture_size", "1024");
formData.append("ss_guidance_strength", "7.5");
formData.append("ss_guidance_rescale", "0.7");
formData.append("ss_sampling_steps", "12");
formData.append("ss_rescale_t", "5.0");
formData.append("shape_guidance", "7.5");
formData.append("shape_rescale", "0.5");
formData.append("shape_steps", "12");
formData.append("shape_rescale_t", "3.0");
formData.append("tex_guidance", "1.0");
formData.append("tex_rescale", "0.0");
formData.append("tex_steps", "12");
formData.append("tex_rescale_t", "3.0");
formData.append("remesh", "true");
formData.append("remesh_band", "1");
formData.append("remesh_project", "0");

const response = await fetch(`${API_BASE_URL}/generate/image-to-3d`, {
  method: "POST",
  body: formData,
});
```

## 6. Text-to-Image-to-3D Endpoint

### Route

`POST /generate/text-to-image-to-3d`

### Content Type

`application/json`

### JSON fields

This route includes all TRELLIS fields from the image route plus Z-Image-Turbo fields.

| Field | Type | Default | Allowed / Notes |
| --- | --- | --- | --- |
| `prompt` | string | none | required, must not be blank |
| `negative_prompt` | string or null | `null` | optional |
| `txt2img_seed` | integer | `42` | `0` to `2147483647` |
| `txt2img_height` | integer | `1024` | `256` to `2048`, divisible by `64` |
| `txt2img_width` | integer | `1024` | `256` to `2048`, divisible by `64` |
| `txt2img_num_inference_steps` | integer | `9` | `1` to `50` |
| `txt2img_guidance_scale` | number | `0.0` | `0.0` to `20.0` |
| `seed` | integer | `0` | TRELLIS seed |
| `randomize_seed` | boolean | `true` | only affects TRELLIS seed |
| `preprocess_image` | boolean | `true` | preprocess generated image before TRELLIS |
| `resolution` | string | `"1024"` | `"512"`, `"1024"`, `"1536"` |
| `decimation_target` | integer | `150000` | `50000` to `500000` |
| `texture_size` | integer | `1024` | `512` to `4096`, multiple of `512` |
| `ss_guidance_strength` | number | `7.5` | `1.0` to `10.0` |
| `ss_guidance_rescale` | number | `0.7` | `0.0` to `1.0` |
| `ss_sampling_steps` | integer | `12` | `1` to `50` |
| `ss_rescale_t` | number | `5.0` | `1.0` to `6.0` |
| `shape_guidance` | number | `7.5` | `1.0` to `10.0` |
| `shape_rescale` | number | `0.5` | `0.0` to `1.0` |
| `shape_steps` | integer | `12` | `1` to `50` |
| `shape_rescale_t` | number | `3.0` | `1.0` to `6.0` |
| `tex_guidance` | number | `1.0` | `0.0` to `10.0` |
| `tex_rescale` | number | `0.0` | `0.0` to `1.0` |
| `tex_steps` | integer | `12` | `1` to `50` |
| `tex_rescale_t` | number | `3.0` | `1.0` to `6.0` |
| `remesh` | boolean | `true` | backend may auto-fallback to `false` |
| `remesh_band` | integer | `1` | `0` to `16` |
| `remesh_project` | integer | `0` | `0` to `16` |

Important note:

- there is no separate `txt2img_randomize_seed` backend field
- if the frontend wants a random text-to-image seed, generate it on the frontend and send it as `txt2img_seed`

### Example

```ts
const payload = {
  prompt: "A stylized bicycle, studio lighting, clean background",
  negative_prompt: "blurry, noisy, low quality",
  txt2img_seed: 42,
  txt2img_height: 1024,
  txt2img_width: 1024,
  txt2img_num_inference_steps: 9,
  txt2img_guidance_scale: 0.0,
  seed: 0,
  randomize_seed: true,
  preprocess_image: true,
  resolution: "1024",
  decimation_target: 150000,
  texture_size: 1024,
  ss_guidance_strength: 7.5,
  ss_guidance_rescale: 0.7,
  ss_sampling_steps: 12,
  ss_rescale_t: 5.0,
  shape_guidance: 7.5,
  shape_rescale: 0.5,
  shape_steps: 12,
  shape_rescale_t: 3.0,
  tex_guidance: 1.0,
  tex_rescale: 0.0,
  tex_steps: 12,
  tex_rescale_t: 3.0,
  remesh: true,
  remesh_band: 1,
  remesh_project: 0
};

const response = await fetch(`${API_BASE_URL}/generate/text-to-image-to-3d`, {
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify(payload),
});
```

## 7. Accepted Response

Both generation routes return the same accepted response:

```json
{
  "job_id": "7e53c2b1e5e64b2da6b9b6b4b3f0fbc2",
  "status": "queued"
}
```

Frontend requirements:

- store `job_id`
- begin polling immediately

## 8. Result Polling Response

### Route

`GET /result/{job_id}`

### Response shape

```json
{
  "id": "7e53c2b1e5e64b2da6b9b6b4b3f0fbc2",
  "kind": "text_to_image_to_3d",
  "status": "succeeded",
  "created_at": "2026-03-11T10:00:00+00:00",
  "started_at": "2026-03-11T10:00:02+00:00",
  "completed_at": "2026-03-11T10:01:10+00:00",
  "submitted_params": {},
  "resolved_params": {},
  "resolved_seeds": {},
  "error": null,
  "artifacts": {
    "glb": "https://backend-url/result/7e53.../glb",
    "preview_image": "https://backend-url/result/7e53.../preview-image"
  }
}
```

### Status values

| Status | Meaning |
| --- | --- |
| `queued` | waiting for GPU worker |
| `running` | actively generating |
| `succeeded` | generation completed |
| `failed` | generation failed |

### Fields the frontend should use

| Field | Usage |
| --- | --- |
| `submitted_params` | echo of original request |
| `resolved_params` | actual parameters used after backend resolution |
| `resolved_seeds` | actual seed values used |
| `error` | display on failure |
| `artifacts.preview_image` | show the exact image passed into TRELLIS |
| `artifacts.glb` | download or load into 3D viewer |

Important notes:

- `resolved_params.seed` is the actual TRELLIS seed after backend randomization
- `resolved_params.remesh_used` is the actual remesh mode used after fallback
- `resolved_params.mesh_simplify_target` is informational and backend-managed
- `resolved_seeds.txt2img_seed` is present only for text-to-image-to-3d jobs

## 9. Artifact Endpoints

### Preview image

`GET /result/{job_id}/preview-image`

This returns the exact 2D image used by TRELLIS after preprocessing.

Use this in the UI as:

- the preview card
- "generated input image"
- "processed input"

### GLB

`GET /result/{job_id}/glb`

This returns the final `model/gltf-binary` file.

Use this in the UI as:

- download button
- model viewer input

## 10. Parameter Fidelity Verification

The frontend-facing generation parameters are directly applied to backend generation.

### Z-Image-Turbo application

These text-route fields are used directly in the Z-Image-Turbo call:

- `prompt`
- `negative_prompt`
- `txt2img_seed`
- `txt2img_height`
- `txt2img_width`
- `txt2img_num_inference_steps`
- `txt2img_guidance_scale`

### TRELLIS application

These fields are used directly in TRELLIS generation:

- `seed`
- `preprocess_image`
- `resolution`
- `ss_guidance_strength`
- `ss_guidance_rescale`
- `ss_sampling_steps`
- `ss_rescale_t`
- `shape_guidance`
- `shape_rescale`
- `shape_steps`
- `shape_rescale_t`
- `tex_guidance`
- `tex_rescale`
- `tex_steps`
- `tex_rescale_t`

### GLB postprocess application

These fields are used directly in GLB export:

- `decimation_target`
- `texture_size`
- `remesh`
- `remesh_band`
- `remesh_project`

### Backend-managed only

These are not frontend parameters and should not be exposed as normal UI generation controls:

- `mesh_simplify_target`
- `LOW_VRAM`
- `ZIMAGE_KEEP_ON_GPU`
- `HIGH_VRAM_THRESHOLD_GB`
- `MAX_QUEUE_SIZE`
- `MODEL_ROOT`
- model path environment variables
- cache/result directory environment variables

These are infrastructure/runtime controls, not user generation controls.

## 11. Error Handling

### `422 Unprocessable Entity`

Causes:

- invalid image upload
- missing required fields
- invalid ranges
- blank prompt
- invalid image dimensions
- invalid texture size

Frontend handling:

- show field-level validation when possible
- otherwise show returned backend error text

### `503 Service Unavailable`

Causes:

- models not loaded
- generation queue full
- health not ready

Frontend handling:

- disable generation if `/health` is not ready
- show retry UI for queue full

### `404 Not Found`

Causes:

- unknown `job_id`
- artifact not ready or missing

Frontend handling:

- stop polling and show error

## 12. Frontend UX Recommendations

Recommended UI sections:

1. service health
2. generation mode selector
3. image upload or text prompt section
4. basic generation settings
5. advanced settings accordion
6. job status area
7. preview image area
8. GLB viewer/download area

### Recommended basic controls

- mode switch:
  - image-to-3d
  - text-to-image-to-3d
- prompt textarea for text route
- image uploader for image route
- seed field
- randomize seed toggle
- preprocess image toggle
- resolution selector
- target faces
- texture size
- generate button

### Recommended advanced controls

Expose all sampler and remesh controls:

- sparse structure settings
- shape settings
- material settings
- remesh settings
- text-to-image advanced settings on text route

### Status UX

Show:

- queued
- running
- succeeded
- failed

Suggested text:

- `queued`: "Waiting for GPU worker"
- `running`: "Generating 3D asset"
- `failed`: show `error`

### Preview UX

Use `artifacts.preview_image` to show:

- uploaded image after preprocessing
- or generated image after text-to-image and preprocessing

This is valuable because it helps the user understand what TRELLIS actually received.

## 13. Frontend TypeScript Interfaces

```ts
export type HealthResponse = {
  status: "ok" | "error";
  gpu_available: boolean;
  models_loaded: boolean;
  queue_depth: number;
  service_commit: string;
  gpu_total_vram_gb: number | null;
  resolved_low_vram: boolean | null;
  resolved_zimage_keep_on_gpu: boolean | null;
  startup_error: string | null;
};

export type JobAcceptedResponse = {
  job_id: string;
  status: "queued";
};

export type ArtifactUrls = {
  glb: string | null;
  preview_image: string | null;
};

export type JobResultResponse = {
  id: string;
  kind: "image_to_3d" | "text_to_image_to_3d";
  status: "queued" | "running" | "succeeded" | "failed";
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  submitted_params: Record<string, unknown>;
  resolved_params: Record<string, unknown> | null;
  resolved_seeds: Record<string, number> | null;
  error: string | null;
  artifacts: ArtifactUrls | null;
};
```

## 14. Things the Frontend Must Not Assume

- do not assume generation is synchronous
- do not assume `remesh=true` means remesh was actually used
- do not assume `seed` is final when `randomize_seed=true`
- do not assume preview image equals raw upload
- do not assume every job has `txt2img_seed`
- do not assume `/health` is always ready immediately after deployment start

## 15. Frontend Completion Checklist

The frontend is complete when it can:

- read `API_BASE_URL`
- call `/health`
- submit image jobs with multipart form data
- submit text jobs with JSON
- poll `/result/{job_id}`
- show queue/running/success/failure states
- show backend error text
- render or download `preview-image`
- render or download `glb`
- expose all user generation controls listed above
- preserve exact backend field names


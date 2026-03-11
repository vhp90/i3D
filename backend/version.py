"""Pinned revision metadata used by the backend packaging workflow."""

SERVICE_COMMIT = "9c4f7a02095afbfac20d75a8e15fd74aa43553bb"

MODEL_REVISIONS = {
    "trellis2": {
        "repo_id": "microsoft/TRELLIS.2-4B",
        "revision": "af44b45f2e35a493886929c6d786e563ec68364d",
        "target_dir": "TRELLIS.2-4B",
    },
    "trellis_image_large": {
        "repo_id": "microsoft/TRELLIS-image-large",
        "revision": "25e0d31ffbebe4b5a97464dd851910efc3002d96",
        "target_dir": "TRELLIS-image-large",
    },
    "z_image_turbo": {
        "repo_id": "dimitribarbot/Z-Image-Turbo-BF16",
        "revision": "e11f18c054525642077b44c5edf00b99515a6182",
        "target_dir": "Z-Image-Turbo-BF16",
    },
    "dinov3": {
        "repo_id": "facebook/dinov3-vitl16-pretrain-lvd1689m",
        "revision": "ea8dc2863c51be0a264bab82070e3e8836b02d51",
        "target_dir": "dinov3-vitl16-pretrain-lvd1689m",
    },
    "birefnet": {
        "repo_id": "briaai/RMBG-2.0",
        "revision": "4bc511b89a830612100db4e22d93712c3ae7befa",
        "target_dir": "RMBG-2.0",
    },
}

MODEL_DOWNLOAD_GROUPS = {
    "trellis2": [
        ["README.md", "pipeline.json", "config.json", "metadata.json", "extensions/**", "ckpts/*.json"],
        ["ckpts/ss_flow_img_dit_1_3B_64_bf16.safetensors"],
        ["ckpts/slat_flow_img2shape_dit_1_3B_512_bf16.safetensors"],
        ["ckpts/slat_flow_img2shape_dit_1_3B_1024_bf16.safetensors"],
        ["ckpts/slat_flow_imgshape2tex_dit_1_3B_512_bf16.safetensors"],
        ["ckpts/slat_flow_imgshape2tex_dit_1_3B_1024_bf16.safetensors"],
    ],
    "trellis_image_large": [
        ["README.md", "pipeline.json", "config.json", "metadata.json", "extensions/**", "ckpts/*.json"],
        ["ckpts/ss_flow_img_dit_L_16l8_fp16.safetensors"],
        ["ckpts/slat_flow_img_dit_L_64l8p2_fp16.safetensors"],
    ],
    "z_image_turbo": [
        ["model_index.json", "scheduler/**", "tokenizer/**"],
        ["transformer/config.json", "transformer/diffusion_pytorch_model-00001-of-00002.safetensors"],
        ["transformer/diffusion_pytorch_model-00002-of-00002.safetensors", "transformer/diffusion_pytorch_model.safetensors.index.json"],
        ["text_encoder/config.json", "text_encoder/model-00001-of-00002.safetensors"],
        ["text_encoder/model-00002-of-00002.safetensors", "text_encoder/model.safetensors.index.json"],
        ["vae/**"],
    ],
    "dinov3": [
        ["*.json", "*.md", "model.safetensors"],
    ],
    "birefnet": [
        ["*"],
    ],
}

DEPENDENCY_REVISIONS = {
    "diffusers": "e024106534e9688341ed9e98763f808b82ddadd9",
    "transformers": "47b0e478f324b54f177ea7998a0791870fdd0324",
    "utils3d": "9a4eb15e4021b67b12c460c7057d642626897ec8",
}

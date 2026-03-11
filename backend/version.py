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
        "repo_id": "Tongyi-MAI/Z-Image-Turbo",
        "revision": "f332072aa78be7aecdf3ee76d5c247082da564a6",
        "target_dir": "Z-Image-Turbo",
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

DEPENDENCY_REVISIONS = {
    "diffusers": "e024106534e9688341ed9e98763f808b82ddadd9",
    "transformers": "47b0e478f324b54f177ea7998a0791870fdd0324",
    "utils3d": "9a4eb15e4021b67b12c460c7057d642626897ec8",
}

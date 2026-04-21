from __future__ import annotations

from pathlib import Path
import shutil
import sys
import unittest

from fastapi.testclient import TestClient


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.main import create_app
from backend.app.services import feature_lab_service


class FeatureLabApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_path = PROJECT_ROOT / "data" / "runtime" / "test_feature_lab_api"
        if self.temp_path.exists():
            shutil.rmtree(self.temp_path, ignore_errors=True)
        self.temp_path.mkdir(parents=True, exist_ok=True)
        feature_lab_service.FEATURE_LAB_SCHEME_STORE_PATH = self.temp_path / "feature_lab_schemes.json"
        feature_lab_service.FEATURE_LAB_SNAPSHOT_PATH = self.temp_path / "feature_lab_snapshot.json"
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_path, ignore_errors=True)

    def test_create_feature_lab_scheme_includes_dynamic_snapshot(self) -> None:
        response = self.client.post(
            "/api/lab/feature-schemes",
            json={
                "scheme_name": "Top12 相关性候选",
                "task_type": "binary",
                "creation_mode": "correlation_topk",
                "top_k": 12,
                "description": "用于验证更紧凑的 Botnet 二分类方案。",
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["scheme"]["feature_count"], 12)
        self.assertEqual(payload["scheme"]["task_type"], "binary")
        self.assertEqual(payload["scheme"]["creation_mode"], "correlation_topk")
        self.assertTrue(any(item["key"] == payload["scheme"]["key"] for item in payload["snapshot"]["scheme_summaries"]))

        list_response = self.client.get("/api/lab/feature-schemes", params={"task_type": "binary"})
        self.assertEqual(list_response.status_code, 200)
        self.assertTrue(any(item["key"] == payload["scheme"]["key"] for item in list_response.json()))

    def test_delete_feature_lab_scheme_removes_it_from_snapshot(self) -> None:
        create_response = self.client.post(
            "/api/lab/feature-schemes",
            json={
                "scheme_name": "手工特征组合",
                "task_type": "behavior",
                "creation_mode": "custom_manual",
                "features": ["SYN Flag Cnt", "Flow Pkts/s", "Bwd Pkts/s", "Init Bwd Win Byts"],
                "description": "用于验证行为细分的手工候选方案。",
            },
        )
        self.assertEqual(create_response.status_code, 200)
        scheme_key = create_response.json()["scheme"]["key"]

        delete_response = self.client.delete(f"/api/lab/feature-schemes/{scheme_key}")
        self.assertEqual(delete_response.status_code, 200)
        self.assertTrue(delete_response.json()["deleted"])
        self.assertTrue(
            all(item["key"] != scheme_key for item in delete_response.json()["snapshot"]["behavior_lab"]["scheme_summaries"])
        )

        list_response = self.client.get("/api/lab/feature-schemes", params={"task_type": "behavior"})
        self.assertEqual(list_response.status_code, 200)
        self.assertTrue(all(item["key"] != scheme_key for item in list_response.json()))


if __name__ == "__main__":
    unittest.main()

import unittest,tempfile,subprocess,sys,os,json
from pathlib import Path
from unittest.mock import patch
from scripts.activation_guard import verify,ROOT
from sco_refresh import require_refresh_secret
from private_server import make_server
class ActivationTests(unittest.TestCase):
    def test_configuration_and_runtime_negative_control(self):
        verify(ROOT,{"PRODUCTION_ACTIVATION":"false"})
        with self.assertRaisesRegex(ValueError,"Runtime production activation"):
            verify(ROOT,{"PRODUCTION_ACTIVATION":"true"})
        with patch.dict(os.environ,{"PRODUCTION_ACTIVATION":"true"}):
            with self.assertRaisesRegex(ValueError,"activation is disabled"):make_server(None,"TEST-disposable-password")
    def test_missing_refresh_secret_blocks_before_archive(self):
        from sco_refresh import main
        with patch.dict(os.environ,{"SCO_REFRESH_SECRET":""}),patch("sco_refresh.official_archive") as archive,patch("sys.argv",["sco_refresh.py","--snapshot","TEST-snapshot.sqlite","--report","TEST-report.json"]):
            with self.assertRaisesRegex(ValueError,"Configure SCO_REFRESH_SECRET"):require_refresh_secret()
            with self.assertRaises(SystemExit):main()
            archive.assert_not_called()
    def test_nonconforming_compose_or_gate_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"deployment").mkdir();(root/".github/workflows").mkdir(parents=True)
            (root/"deployment/.env.example").write_text("PRODUCTION_ACTIVATION=false\n")
            (root/"deployment/compose.yml").write_text("PRODUCTION_ACTIVATION: 'false'\n")
            (root/".github/workflows/test.yml").write_text("PRODUCTION_ACTIVATION: 'false'\n")
            gate=root/"hygiene-gate.json";gate.write_text(json.dumps({"production_activation":False}))
            verify(root,{})
            gate.write_text(json.dumps({"production_activation":True}))
            with self.assertRaisesRegex(ValueError,"Gate production activation"):verify(root,{})
            gate.write_text(json.dumps({"production_activation":False}))
            (root/"deployment/compose.yml").write_text("PRODUCTION_ACTIVATION: 'true'\n")
            with self.assertRaisesRegex(ValueError,"Compose production activation"):verify(root,{})

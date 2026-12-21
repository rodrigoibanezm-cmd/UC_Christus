import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from .aggregate import aggregate, CRITERIA

class AggregateContract(unittest.TestCase):
    def test_complete_and_incomplete(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            path=root/"evaluation/objective13_blind"
            path.mkdir(parents=True)
            case={"id":"B","expected_result":"revisar"}
            (path/"cases.json").write_text(json.dumps([case]))
            metrics=root/"metrics"
            metrics.mkdir()
            with patch("evaluation.objective14.aggregate.ROOT",root), patch(
                "evaluation.objective14.aggregate.original",return_value=[{"id":"A","expected_result":"revisar"}]):
                def shard(mode,identifier):
                    p=metrics/mode
                    p.mkdir()
                    (p/"objective14-results.json").write_text(json.dumps({
                        "summary":{"mode":mode,"sos_enabled":False,"model_version":"semantic-local-3"},
                        "rows":[{"id":identifier,"expected":"revisar","result":"revisar","annotated_secrets":0,"criteria":{k:{"expected":"sin_info","actual":"sin_info"} for k in CRITERIA}}]}))
                shard("blind","B")
                result,failed=aggregate(metrics)
                self.assertTrue(failed)
                self.assertFalse(result["original"]["complete"])
                shard("original","A")
                result,failed=aggregate(metrics)
                self.assertFalse(failed)
                self.assertTrue(result["blind"]["complete"])

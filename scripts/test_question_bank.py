#!/usr/bin/env python3
"""Question-bank loader tests for monolithic and channel-sharded layouts."""

import json
import sys
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
sys.path.insert(0, str(HERE))

import question_bank as qb  # noqa: E402


def _question(question_id, role_family="soc", prompt=None):
    return {
        "question_id": question_id,
        "role_family": role_family,
        "prompt": prompt or "prompt-" + question_id,
    }


class QuestionBankLoaderTest(unittest.TestCase):
    def _write_sharded(self, root, questions_by_shard):
        data = root / "data"
        shards = data / "question-bank.d"
        shards.mkdir(parents=True)
        entries = []
        for role_family, questions in questions_by_shard.items():
            name = role_family + ".json"
            (shards / name).write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "contract_version": "1.0",
                        "bank_version": "0.2.7",
                        "generated_at": "2026-11-29",
                        "role_family": role_family,
                        "questions": questions,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            entries.append(
                {
                    "role_family": role_family,
                    "path": "question-bank.d/" + name,
                    "question_count": len(questions),
                }
            )
        index = {
            "schema_version": "1.0",
            "contract_version": "1.0",
            "bank_version": "0.2.7",
            "generated_at": "2026-11-29",
            "total_questions": sum(len(v) for v in questions_by_shard.values()),
            "role_family_count": len(entries),
            "shards": entries,
        }
        path = data / "question-bank.json"
        path.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        return path

    def test_monolithic_bank_loads(self):
        bank = qb.load_question_bank(SKILL_DIR / "data" / "question-bank.json")
        self.assertEqual(bank["bank_version"], "0.2.7")
        self.assertEqual(len(bank["questions"]), 270)

    def test_sharded_bank_merges_in_declared_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_sharded(
                Path(tmp),
                {
                    "soc": [_question("q-soc")],
                    "software_engineering": [
                        _question("q-soft", "software_engineering")
                    ],
                },
            )
            bank = qb.load_question_bank(path)
            self.assertEqual(
                [item["question_id"] for item in bank["questions"]],
                ["q-soc", "q-soft"],
            )
            self.assertEqual(bank["bank_version"], "0.2.7")

    def test_sharded_bank_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_sharded(Path(tmp), {"soc": [_question("q-soc")]})
            index = json.loads(path.read_text(encoding="utf-8"))
            index["shards"][0]["path"] = "../../outside.json"
            path.write_text(json.dumps(index), encoding="utf-8")
            with self.assertRaises(qb.QuestionBankError):
                qb.load_question_bank(path)

    def test_sharded_bank_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_sharded(
                Path(tmp),
                {
                    "soc": [_question("duplicate")],
                    "generic": [_question("duplicate", "generic")],
                },
            )
            with self.assertRaises(qb.QuestionBankError):
                qb.load_question_bank(path)

    def test_sharded_bank_rejects_duplicate_role_families(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_sharded(Path(tmp), {"soc": [_question("q-soc")]})
            duplicate = path.parent / "question-bank.d" / "soc-copy.json"
            duplicate.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "contract_version": "1.0",
                        "bank_version": "0.2.7",
                        "generated_at": "2026-11-29",
                        "role_family": "soc",
                        "questions": [
                            _question("q-soc-copy", "soc", "prompt-q-soc-copy")
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            index = json.loads(path.read_text(encoding="utf-8"))
            index["shards"].append(
                {
                    "role_family": "soc",
                    "path": "question-bank.d/soc-copy.json",
                    "question_count": 1,
                }
            )
            index["total_questions"] = 2
            index["role_family_count"] = 2
            path.write_text(json.dumps(index), encoding="utf-8")
            with self.assertRaises(qb.QuestionBankError):
                qb.load_question_bank(path)

    def test_sharded_bank_rejects_question_family_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_sharded(
                Path(tmp),
                {"soc": [_question("q-wrong-family", "data_ai")]},
            )
            with self.assertRaises(qb.QuestionBankError):
                qb.load_question_bank(path)


if __name__ == "__main__":
    unittest.main()

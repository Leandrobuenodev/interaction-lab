import unittest

from backend.app.prompt_store import UnknownPromptVersion, list_prompt_versions, load_prompt_version


class PromptStoreTests(unittest.TestCase):
    def test_all_three_versions_are_loaded_from_versioned_files(self) -> None:
        versions = list_prompt_versions()
        self.assertEqual([item.version for item in versions], ["v1", "v2", "v3"])
        self.assertTrue(all(item.content.strip() for item in versions))

    def test_few_shot_version_extends_explicit_version(self) -> None:
        explicit = load_prompt_version("v2").content
        few_shot = load_prompt_version("v3").content
        self.assertTrue(few_shot.startswith(explicit + "\n"))
        self.assertIn("Exemplos de comportamento esperado:", few_shot)

    def test_unknown_version_is_rejected_without_path_lookup(self) -> None:
        with self.assertRaises(UnknownPromptVersion):
            load_prompt_version("../../README")


if __name__ == "__main__":
    unittest.main()

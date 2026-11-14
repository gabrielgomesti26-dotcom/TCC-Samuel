import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
from samuel.core import sanitize_filename, safe_path, resolve_user_location, DesktopActions, TOOLS


class SamuelActionsTests(unittest.TestCase):
    def test_rejeita_nome_vazio(self):
        with self.assertRaises(ValueError):
            sanitize_filename("")

    def test_rejeita_caminho_traversal(self):
        for bad in ("..", "../etc", "a\\b", "nome:pasta"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                sanitize_filename(bad)

    def test_local_invalido(self):
        with self.assertRaises(ValueError):
            resolve_user_location("C:\\Windows\\System32")

    def test_caminho_fica_na_pasta_conhecida(self):
        with patch("samuel.core.Path.home", return_value=Path("/tmp/samuel-user")):
            self.assertEqual(safe_path("arquivo.txt", "documentos"), Path("/tmp/samuel-user/Documents/arquivo.txt"))

    def test_ferramenta_desconhecida(self):
        result = DesktopActions().run("executar_comando", {"comando": "del C:\\*"})
        self.assertIn("inexistente", result)

    def test_criar_pasta_fake(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as home:
            parent = Path(home) / "Documents"
            parent.mkdir()
            with patch("samuel.core.Path.home", return_value=Path(home)):
                result = DesktopActions().criar_pasta("TCC", "documentos")
            self.assertTrue((parent / "TCC").is_dir())
            self.assertIn("TCC", result)

    def test_nao_remove_sem_confirmacao(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as home:
            parent = Path(home) / "Downloads"
            parent.mkdir()
            path = parent / "exemplo.txt"
            path.write_text("não excluir")
            with patch("samuel.core.Path.home", return_value=Path(home)):
                result = DesktopActions(confirm=lambda _: False).operacao_arquivo("lixeira", "exemplo.txt", "downloads")
            self.assertTrue(path.exists())
            self.assertIn("cancelada", result)

    def test_nao_sobrescreve_arquivo(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as home:
            parent = Path(home) / "Documents"
            parent.mkdir()
            (parent / "a.txt").write_text("A")
            (parent / "b.txt").write_text("B")
            with patch("samuel.core.Path.home", return_value=Path(home)):
                result = DesktopActions(confirm=lambda _: True).operacao_arquivo("renomear", "a.txt", "documentos", "b.txt", "documentos")
            self.assertIn("já existe", result)
            self.assertEqual((parent / "b.txt").read_text(), "B")

    def test_houve_remocao_do_shell_arbitrario(self):
        names = [x["function"]["name"] for x in TOOLS]
        self.assertNotIn("executar_comando", names)

    def test_limita_resposta_invalida(self):
        result = DesktopActions().run("criar_pasta", {"nome": "../segredos", "local": "desktop"})
        self.assertIn("não foi concluída", result)


if __name__ == "__main__":
    unittest.main()
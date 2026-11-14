"""Ensaios unitários adicionais do Samuel; não substituem teste em Windows real."""
import unittest
from unittest.mock import MagicMock, patch
from tempfile import TemporaryDirectory
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from samuel.core import DesktopActions, TOOLS, sanitize_filename, safe_path, resolve_user_location


class ValidacaoEAcaoTestes(unittest.TestCase):
    def test_11_nome_com_acentos_e_valido(self):
        self.assertEqual(sanitize_filename('  Relatório da ação.txt  '), 'Relatório da ação.txt')

    def test_12_espacos_apenas_sao_invalidos(self):
        with self.assertRaises(ValueError):
            sanitize_filename('   ')

    def test_13_nome_com_controle_e_invalido(self):
        with self.assertRaises(ValueError):
            sanitize_filename('teste\x01.txt')

    def test_14_nomes_reservados_do_windows_sao_invalidos(self):
        for nome in ['CON', 'con.txt', 'PRN', 'AUX.csv', 'NUL', 'COM1', 'LPT9']:
            with self.subTest(nome=nome), self.assertRaises(ValueError):
                sanitize_filename(nome)

    def test_15_nome_com_ponto_final_e_invalido(self):
        with self.assertRaises(ValueError):
            sanitize_filename('relatorio.')

    def test_16_alias_documentos_funciona(self):
        with patch('samuel.core.Path.home', return_value=Path('/tmp/samuel_qa')):
            self.assertEqual(resolve_user_location('DOCUMENTS'), Path('/tmp/samuel_qa/Documents'))

    def test_17_local_padrao_e_desktop(self):
        with patch('samuel.core.Path.home', return_value=Path('/tmp/samuel_qa')):
            self.assertEqual(safe_path('arquivo.txt', ''), Path('/tmp/samuel_qa/Desktop/arquivo.txt'))

    def test_18_pasta_ja_criada_retorna_existente(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / 'Documents'; base.mkdir()
            (base / 'TCC').mkdir()
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().criar_pasta('TCC', 'documentos')
            self.assertIn('TCC', retorno)
            self.assertTrue((base / 'TCC').is_dir())

    def test_19_listagem_vazia(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / 'Documents').mkdir()
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().listar_arquivos('documentos')
            self.assertIn('vazia', retorno)

    def test_20_listagem_inclui_arquivo(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'Documents'; folder.mkdir()
            (folder / 'prova.txt').write_text('prova', encoding='utf-8')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().listar_arquivos('documentos')
            self.assertIn('prova.txt', retorno)

    def test_21_copia_arquivo_sem_alterar_original(self):
        with TemporaryDirectory() as tmp:
            origem = Path(tmp) / 'Documents'; destino = Path(tmp) / 'Downloads'
            origem.mkdir(); destino.mkdir()
            (origem / 'exemplo.txt').write_text('TCC', encoding='utf-8')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().operacao_arquivo('copiar', 'exemplo.txt', 'documentos', 'copia.txt', 'downloads')
            self.assertIn('realizada', retorno)
            self.assertEqual((origem / 'exemplo.txt').read_text(encoding='utf-8'), 'TCC')
            self.assertEqual((destino / 'copia.txt').read_text(encoding='utf-8'), 'TCC')

    def test_22_copia_pasta_recursiva(self):
        with TemporaryDirectory() as tmp:
            origem = Path(tmp) / 'Documents'; destino = Path(tmp) / 'Downloads'
            origem.mkdir(); destino.mkdir()
            (origem / 'Dados').mkdir(); (origem / 'Dados' / 'a.txt').write_text('A')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().operacao_arquivo('copiar', 'Dados', 'documentos', 'Backup', 'downloads')
            self.assertIn('realizada', retorno)
            self.assertEqual((destino / 'Backup' / 'a.txt').read_text(), 'A')

    def test_23_cancelamento_de_movimento(self):
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / 'Documents'; b = Path(tmp) / 'Downloads'; a.mkdir(); b.mkdir()
            (a / 'a.txt').write_text('A')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions(confirm=lambda _: False).operacao_arquivo('mover', 'a.txt', 'documentos', 'a.txt', 'downloads')
            self.assertIn('cancelada', retorno)
            self.assertTrue((a / 'a.txt').exists())
            self.assertFalse((b / 'a.txt').exists())

    def test_24_movimento_confirmado(self):
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / 'Documents'; b = Path(tmp) / 'Downloads'; a.mkdir(); b.mkdir()
            (a / 'a.txt').write_text('A')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions(confirm=lambda _: True).operacao_arquivo('mover', 'a.txt', 'documentos', 'a.txt', 'downloads')
            self.assertIn('realizada', retorno)
            self.assertFalse((a / 'a.txt').exists())
            self.assertEqual((b / 'a.txt').read_text(), 'A')

    def test_25_renomear_confirmado(self):
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / 'Documents'; a.mkdir(); (a / 'velho.txt').write_text('x')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions(confirm=lambda _: True).operacao_arquivo('renomear', 'velho.txt', 'documentos', 'novo.txt')
            self.assertIn('realizada', retorno)
            self.assertTrue((a / 'novo.txt').exists())
            self.assertFalse((a / 'velho.txt').exists())

    def test_26_arquivo_ausente(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / 'Documents').mkdir()
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().operacao_arquivo('copiar', 'nada.txt', 'documentos')
            self.assertIn('Não encontrei', retorno)

    def test_27_origem_e_destino_iguais(self):
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / 'Documents'; a.mkdir(); (a / 'a.txt').write_text('x')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().operacao_arquivo('copiar', 'a.txt', 'documentos')
            self.assertIn('iguais', retorno)

    def test_28_destino_sem_pasta(self):
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / 'Documents'; a.mkdir(); (a / 'a.txt').write_text('x')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().operacao_arquivo('copiar', 'a.txt', 'documentos', 'a.txt', 'downloads')
            self.assertIn('não existe', retorno)

    def test_29_acao_desconhecida(self):
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / 'Documents'; a.mkdir(); (a / 'a.txt').write_text('x')
            with patch('samuel.core.Path.home', return_value=Path(tmp)):
                retorno = DesktopActions().run('operacao_arquivo', {'acao':'apagar_tudo', 'nome':'a.txt', 'local':'documentos'})
            self.assertIn('não foi concluída', retorno)
            self.assertTrue((a / 'a.txt').exists())

    def test_30_argumentos_malformados(self):
        self.assertIn('inválidos', DesktopActions().run('criar_pasta', 'texto'))

    def test_31_argumentos_faltantes(self):
        self.assertIn('não foi concluída', DesktopActions().run('criar_pasta', {}))

    def test_32_lista_de_ferramentas_sem_repeticoes(self):
        names = [x['function']['name'] for x in TOOLS]
        self.assertEqual(len(names), len(set(names)))

    def test_33_pesquisa_vazia_bloqueada(self):
        with self.assertRaises(ValueError):
            DesktopActions.pesquisar_web('  ')

    def test_34_pesquisa_url_codifica_acentos(self):
        with patch('samuel.core.webbrowser.open', return_value=True) as fn:
            texto = DesktopActions.pesquisar_web('acessibilidade & inclusão')
        url = fn.call_args.args[0]
        self.assertEqual(parse_qs(urlparse(url).query)['q'][0], 'acessibilidade & inclusão')
        self.assertIn('Solicitada', texto)

    def test_35_pesquisa_erro_ao_abrir_navegador(self):
        with patch('samuel.core.webbrowser.open', return_value=False):
            self.assertIn('não confirmou', DesktopActions.pesquisar_web('python'))

    def test_36_so_windows_para_gui(self):
        with patch('samuel.core.is_windows', return_value=False):
            with self.assertRaises(RuntimeError):
                DesktopActions().require_windows()

    def test_37_espera_limitada_a_cinco_segundos(self):
        with patch('samuel.core.time.sleep') as sleeper:
            retorno = DesktopActions.esperar(99)
        sleeper.assert_called_once_with(5)
        self.assertIn('5.0', retorno)

    def test_38_espera_negativa_vira_zero(self):
        with patch('samuel.core.time.sleep') as sleeper:
            retorno = DesktopActions.esperar(-1)
        sleeper.assert_called_once_with(0)
        self.assertIn('0.0', retorno)

    def test_39_nome_app_com_injecao_e_bloqueado(self):
        with patch('samuel.core.is_windows', return_value=True):
            with self.assertRaises(ValueError):
                DesktopActions().abrir_aplicativo('notepad.exe & del *')

    def test_40_abrir_alias_por_path_sem_shell(self):
        with patch('samuel.core.is_windows', return_value=True), \
             patch('samuel.core.shutil.which', return_value='C:\\Windows\\notepad.exe') as which, \
             patch('samuel.core.subprocess.Popen') as proc:
            msg = DesktopActions().abrir_aplicativo('bloco de notas')
        which.assert_called_once_with('notepad.exe')
        proc.assert_called_once_with(['C:\\Windows\\notepad.exe'], shell=False)
        self.assertIn('Solicitei', msg)

    def test_41_abertura_vazia_recusada(self):
        with patch('samuel.core.is_windows', return_value=True):
            with self.assertRaises(ValueError):
                DesktopActions().abrir_aplicativo('   ')

    def test_42_sem_ferramenta_de_terminal(self):
        names = [x['function']['name'] for x in TOOLS]
        self.assertFalse(any(n in names for n in ('executar_comando', 'powershell', 'cmd')))


if __name__ == '__main__':
    unittest.main()
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from argon2 import PasswordHasher, Type, extract_parameters

from app import create_app


EMAIL = "agente@example.com"
SENHA = "Guardiao ficticio 03!"
OUTRA_SENHA = "Outra senha ficticia!"


class TestAutenticacao(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.banco = Path(pasta.name) / "teste.sqlite3"
        self.app = create_app(self.banco)
        self.app.config["TESTING"] = True
        self.cliente = self.app.test_client()

    def cadastrar(self, email=EMAIL, senha=SENHA):
        return self.cliente.post("/cadastro", json={"email": email, "senha": senha})

    def login(self, email=EMAIL, senha=SENHA):
        return self.cliente.post("/login", json={"email": email, "senha": senha})

    def usuarios(self):
        with closing(sqlite3.connect(self.banco)) as conexao:
            return conexao.execute("SELECT * FROM usuarios ORDER BY email").fetchall()

    def test_cadastro_valido(self):
        resposta = self.cadastrar(email="  Agente@EXAMPLE.COM  ")
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.get_json(), {"email": EMAIL})
        self.assertEqual(self.usuarios()[0][0], EMAIL)

    def test_login_valido_abre_sessao(self):
        self.assertEqual(self.cadastrar().status_code, 201)
        self.assertEqual(self.cliente.get("/sessao").status_code, 401)

        resposta = self.login(email="AGENTE@example.com")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.get_json(), {"email": EMAIL})
        self.assertIn("HttpOnly", resposta.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", resposta.headers["Set-Cookie"])
        self.assertEqual(self.cliente.get("/sessao").get_json(), {"email": EMAIL})
        self.assertEqual(self.app.test_client().get("/sessao").status_code, 401)

    def test_senha_incorreta(self):
        self.assertEqual(self.cadastrar().status_code, 201)
        resposta = self.login(senha=OUTRA_SENHA)
        self.assertEqual(resposta.status_code, 401)
        self.assertEqual(self.cliente.get("/sessao").status_code, 401)

        desconhecido = self.login(email="desconhecido@example.com")
        self.assertEqual(desconhecido.status_code, 401)
        self.assertEqual(desconhecido.get_json(), resposta.get_json())

    def test_entrada_invalida(self):
        corpos = (
            [],
            {"email": EMAIL},
            {"email": "email-invalido", "senha": SENHA},
            {"email": EMAIL, "senha": "curta"},
            {"email": EMAIL, "senha": "a" * 129},
            {"email": EMAIL, "senha": 123},
            {"email": EMAIL, "senha": "invalida" * 2 + "\ud800"},
        )
        for rota in ("/cadastro", "/login"):
            for corpo in corpos:
                with self.subTest(rota=rota, corpo=corpo):
                    resposta = self.cliente.post(rota, json=corpo)
                    self.assertEqual(resposta.status_code, 400)
            with self.subTest(rota=rota, formato="JSON incompleto"):
                resposta = self.cliente.post(rota, data="{", content_type="application/json")
                self.assertEqual(resposta.status_code, 400)
        self.assertEqual(self.usuarios(), [])

    def test_corpo_acima_do_limite(self):
        for rota in ("/cadastro", "/login"):
            with self.subTest(rota=rota):
                resposta = self.cliente.post(rota, json={"email": EMAIL, "senha": "a" * 4096})
                self.assertEqual(resposta.status_code, 413)
        self.assertEqual(self.usuarios(), [])

    def test_cadastro_duplicado_preserva_conta(self):
        self.assertEqual(self.cadastrar().status_code, 201)
        original = self.usuarios()
        resposta = self.cadastrar(email="  AGENTE@EXAMPLE.COM  ", senha=OUTRA_SENHA)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(self.usuarios(), original)
        self.assertEqual(self.login(senha=OUTRA_SENHA).status_code, 401)
        self.assertEqual(self.login().status_code, 200)

    def test_hash_persiste_apos_reabrir_banco(self):
        self.assertEqual(self.cadastrar().status_code, 201)
        (usuario,) = self.usuarios()
        email, senha_hash = usuario
        self.assertEqual(email, EMAIL)
        self.assertNotIn(SENHA, senha_hash)
        self.assertEqual(extract_parameters(senha_hash).type, Type.ID)
        self.assertTrue(PasswordHasher().verify(senha_hash, SENHA))
        self.assertNotIn(SENHA.encode(), self.banco.read_bytes())

        novo_app = create_app(self.banco)
        novo_cliente = novo_app.test_client()
        resposta = novo_cliente.post("/login", json={"email": EMAIL, "senha": SENHA})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.usuarios(), [usuario])

    def test_mesma_senha_gera_hashes_distintos(self):
        self.assertEqual(self.cadastrar().status_code, 201)
        self.assertEqual(self.cadastrar(email="batedor@example.com").status_code, 201)
        primeiro, segundo = self.usuarios()
        self.assertNotEqual(primeiro[1], segundo[1])
        self.assertTrue(PasswordHasher().verify(primeiro[1], SENHA))
        self.assertTrue(PasswordHasher().verify(segundo[1], SENHA))

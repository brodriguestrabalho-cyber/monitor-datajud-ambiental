from datetime import datetime, timedelta
import json
import os
import time
import requests

API_KEY = os.environ.get(
    "DATAJUD_API_KEY",
    "cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw==",
)
BASE_URL = "https://api-publica.datajud.cnj.jus.br"

TRIBUNAIS = [
    "api_publica_stj",
    "api_publica_stf",
    "api_publica_trf1",
    "api_publica_trf2",
    "api_publica_trf3",
    "api_publica_trf4",
    "api_publica_trf5",
    "api_publica_trf6",
    "api_publica_tjac",
    "api_publica_tjal",
    "api_publica_tjam",
    "api_publica_tjap",
    "api_publica_tjba",
    "api_publica_tjce",
    "api_publica_tjdft",
    "api_publica_tjes",
    "api_publica_tjgo",
    "api_publica_tjma",
    "api_publica_tjmg",
    "api_publica_tjms",
    "api_publica_tjmt",
    "api_publica_tjpa",
    "api_publica_tjpb",
    "api_publica_tjpe",
    "api_publica_tjpi",
    "api_publica_tjpr",
    "api_publica_tjrj",
    "api_publica_tjrn",
    "api_publica_tjro",
    "api_publica_tjrr",
    "api_publica_tjrs",
    "api_publica_tjsc",
    "api_publica_tjse",
    "api_publica_tjsp",
    "api_publica_tjto",
]

ASSUNTOS_AMBIENTAIS = [
    9994,
    10110,
    10113,
    10116,
    10119,
    11828,
    11829,
    3633,
    10932,
]
CLASSES_MONITORADAS = [
    268,
    334,
    335,
    355,
    375,
    308,
    11955,
    14734,
    10967,
    311,
    1268,
    15170,
    309,
    312,
    313,
    314,
    315,
    310,
    11793,
    303,
    307,
    304,
    305,
    306,
    269,
    274,
    275,
    276,
    270,
    1727,
    281,
    283,
    10943,
    10944,
    282,
    277,
    280,
    12121,
    279,
    1731,
    1733,
    271,
    273,
    272,
    278,
    284,
    292,
    293,
    294,
    295,
    297,
    14701,
    1710,
    299,
    300,
    302,
    12122,
    285,
    289,
    288,
    287,
    11798,
    290,
    291,
    12394,
    316,
    1717,
    14123,
    327,
    1715,
    317,
    324,
    322,
    321,
    323,
    319,
    320,
    318,
    331,
    14678,
    11787,
    1719,
    325,
    432,
    11788,
    12077,
    11789,
    11790,
    1178,
    332,
    433,
    333,
    11791,
    1291,
    328,
    330,
    329,
    326,
    412,
    413,
    1711,
    1712,
    1729,
    417,
    416,
    418,
    419,
    420,
    421,
    422,
    424,
    425,
    426,
    11398,
    1730,
    427,
    428,
]
MOVIMENTOS_SENTENCA = [193, 219, 220, 221, 466, 12200, 12164]


def buscar_dados(dias_retroativos=7):
  data_fim = datetime.now().strftime("%Y-%m-%d")
  data_inicio = (datetime.now() - timedelta(days=dias_retroativos)).strftime(
      "%Y-%m-%d"
  )
  novos = []
  headers = {
      "Authorization": f"APIKey {API_KEY}",
      "Content-Type": "application/json",
  }

  for trib in TRIBUNAIS:
    url = f"{BASE_URL}/{trib}/_search"
    query = {
        "size": 1000,
        "query": {
            "bool": {
                "must": [
                    {"terms": {"assuntos.codigo": ASSUNTOS_AMBIENTAIS}},
                    {"terms": {"classe.codigo": CLASSES_MONITORADAS}},
                    {
                        "bool": {
                            "should": [
                                {
                                    "range": {
                                        "dataAjuizamento": {
                                            "gte": data_inicio.replace("-", "")
                                            + "000000"
                                        }
                                    }
                                },
                                {
                                    "nested": {
                                        "path": "movimentos",
                                        "query": {
                                            "bool": {
                                                "must": [
                                                    {
                                                        "terms": {
                                                            "movimentos.codigo": (
                                                                MOVIMENTOS_SENTENCA
                                                            )
                                                        }
                                                    },
                                                    {
                                                        "range": {
                                                            "movimentos.dataHora": {
                                                                "gte": (
                                                                    data_inicio
                                                                ),
                                                                "lte": data_fim,
                                                            }
                                                        }
                                                    },
                                                ]
                                            }
                                        },
                                    }
                                },
                            ],
                            "minimum_should_match": 1,
                        }
                    },
                ]
            }
        },
        "_source": [
            "numeroProcesso",
            "tribunal",
            "classe",
            "orgaoJulgador",
            "assuntos",
            "movimentos",
            "dataAjuizamento",
            "grau",
        ],
    }

    try:
      resp = requests.post(url, headers=headers, json=query, timeout=25)
      if resp.status_code != 200:
        continue
      for hit in resp.json().get("hits", {}).get("hits", []):
        src = hit["_source"]
        ajuiz_raw = str(src.get("dataAjuizamento", ""))
        data_ajuiz = (
            f"{ajuiz_raw[:4]}-{ajuiz_raw[4:6]}-{ajuiz_raw[6:8]}"
            if len(ajuiz_raw) >= 8
            else ""
        )
        sents = [
            m
            for m in src.get("movimentos", [])
            if m.get("codigo") in MOVIMENTOS_SENTENCA
            and data_inicio <= m.get("dataHora", "")[:10] <= data_fim
        ]

        tipo_evento = "Novo Processo / Procedimento"
        data_ref = data_ajuiz
        detalhe_mov = "Distribuição / Autuação"

        if sents:
          ultima_sent = sents[-1]
          tipo_evento = "Sentença / Decisão"
          data_ref = ultima_sent.get("dataHora", "")[:10]
          detalhe_mov = ultima_sent.get("nome", "Sentença")

        if not data_ref:
          continue

        chave = f"{src.get('numeroProcesso')}_{tipo_evento}_{data_ref}"
        novos.append({
            "id": chave,
            "tribunal": src.get(
                "tribunal", trib.replace("api_publica_", "").upper()
            ),
            "grau": src.get("grau", ""),
            "npu": src.get("numeroProcesso", ""),
            "classe_cod": src.get("classe", {}).get("codigo", ""),
            "classe_nome": src.get("classe", {}).get("nome", ""),
            "orgao": src.get("orgaoJulgador", {}).get("nome", ""),
            "assuntos": ", ".join(
                [a.get("nome", "") for a in src.get("assuntos", [])]
            ),
            "evento": tipo_evento,
            "detalhe": detalhe_mov,
            "data": data_ref,
        })
      time.sleep(0.2)
    except Exception:
      continue

  # Carrega histórico existente e mescla sem duplicar
  historico = {}
  if os.path.exists("dados.json"):
    with open("dados.json", "r", encoding="utf-8") as f:
      conteudo = json.load(f)
      for item in conteudo.get("registros", []):
        historico[item["id"]] = item

  for item in novos:
    historico[item["id"]] = item

  saida = {
      "atualizado_em": datetime.now().strftime("%d/%m/%Y %H:%M UTC"),
      "registros": list(historico.values()),
  }

  with open("dados.json", "w", encoding="utf-8") as f:
    json.dump(saida, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
  buscar_dados(dias_retroativos=7)

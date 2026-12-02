# Canonical schema (issue #23): one list for both houses, in this order.
# A column that a house does not have is written empty.
CANONICAL_COLUMNS = [
    # Shared (14)
    "id", "sigla_tipo", "numero", "ano", "nome_projeto", "ementa", "autor",
    "data_apresentacao", "data_tramitacao", "hora_tramitacao", "url_tramitacao",
    "descricao_situacao", "despacho", "temas",
    # Câmara only (27)
    "uri", "cod_tipo", "hora_apresentacao", "uri_orgao_numerador", "uri_autores",
    "descricao_tipo", "ementa_detalhada", "keywords", "uri_prop_principal",
    "uri_prop_anterior", "uri_prop_posterior", "url_inteiro_teor", "urn_final",
    "texto", "justificativa", "sequencia", "sigla_orgao", "uri_orgao",
    "uri_ultimo_relator", "regime", "cod_tipo_tramitacao", "cod_situacao",
    "descricao_tramitacao", "url", "ambito", "apreciacao", "cargo",
    # Senado only (13)
    "sigla_casa_identificacao_materia", "nome_casa_identificacao_materia",
    "identificacao_processo", "indicador_tramitando", "apelido_materia",
    "casa_iniciadora_no_legislativo", "numero_republicacao_mpv",
    "indicador_complementar", "data_assinatura", "assunto_especifico_cod",
    "assunto_especifico_desc", "assunto_geral_cod", "assunto_geral_desc",
    # Model outputs (6), added by run_models.py
    "tema_1", "tema_2", "classification", "probabilities",
    "posicao_llm", "classification_posicao_final",
]

# Source name (as scraped) to canonical name, per house.
RENAME_MAP_CAMARA = {
    # shared
    "id": "id", "siglaTipo": "sigla_tipo", "numero": "numero", "ano": "ano",
    "nomeDoProjeto": "nome_projeto", "ementa": "ementa", "autor": "autor",
    "dataApresentacao": "data_apresentacao", "dataDaTramitacao": "data_tramitacao",
    "horaDaTramitacao": "hora_tramitacao", "urlTramitacao": "url_tramitacao",
    "descricaoSituacao": "descricao_situacao", "despacho": "despacho", "temas": "temas",
    # Câmara only
    "uri": "uri", "codTipo": "cod_tipo", "horaApresentacao": "hora_apresentacao",
    "uriOrgaoNumerador": "uri_orgao_numerador", "uriAutores": "uri_autores",
    "descricaoTipo": "descricao_tipo", "ementaDetalhada": "ementa_detalhada",
    "keywords": "keywords", "uriPropPrincipal": "uri_prop_principal",
    "uriPropAnterior": "uri_prop_anterior", "uriPropPosterior": "uri_prop_posterior",
    "urlInteiroTeor": "url_inteiro_teor", "urnFinal": "urn_final", "texto": "texto",
    "justificativa": "justificativa", "sequencia": "sequencia",
    "siglaOrgao": "sigla_orgao", "uriOrgao": "uri_orgao",
    "uriUltimoRelator": "uri_ultimo_relator", "regime": "regime",
    "codTipoTramitacao": "cod_tipo_tramitacao", "codSituacao": "cod_situacao",
    "descricaoTramitacao": "descricao_tramitacao", "url": "url",
    "ambito": "ambito", "apreciacao": "apreciacao", "cargo": "cargo",
}

RENAME_MAP_SENADO = {
    # shared
    "id": "id", "SiglaSubtipoMateria": "sigla_tipo", "NumeroMateria": "numero",
    "AnoMateria": "ano", "NomedoProjeto": "nome_projeto", "Ementa": "ementa",
    "Autor": "autor", "DataApresentacao": "data_apresentacao",
    "DataDaTramitação": "data_tramitacao", "HoraDaTramitação": "hora_tramitacao",
    "UrlTramitacao": "url_tramitacao",
    "MovimentacaoDescricaoSituacao": "descricao_situacao",
    "MovimentacaoDescricao": "despacho", "temas": "temas",
    # Senado only
    "SiglaCasaIdentificacaoMateria": "sigla_casa_identificacao_materia",
    "NomeCasaIdentificacaoMateria": "nome_casa_identificacao_materia",
    "IdentificacaoProcesso": "identificacao_processo",
    "IndicadorTramitando": "indicador_tramitando",
    "ApelidoMateria": "apelido_materia",
    "CasaIniciadoraNoLegislativo": "casa_iniciadora_no_legislativo",
    "NumeroRepublicacaoMpv": "numero_republicacao_mpv",
    "IndicadorComplementar": "indicador_complementar",
    "DataAssinatura": "data_assinatura",
    "AssuntoEspecificoCod": "assunto_especifico_cod",
    "AssuntoEspecificoDesc": "assunto_especifico_desc",
    "AssuntoGeralCod": "assunto_geral_cod",
    "AssuntoGeralDesc": "assunto_geral_desc",
}

RENAME_MAPS = {"camara": RENAME_MAP_CAMARA, "senado": RENAME_MAP_SENADO}


def to_canonical(item, casa):
    """Rename one scraped item from its source names to the canonical schema.

    Returns a new dict so the caller's item is left untouched. Keys that are
    not in the house's rename map are kept as they are (validate_columns drops
    them downstream with a warning, so nothing is silently lost).
    """
    rename_map = RENAME_MAPS[casa]
    return {rename_map.get(key, key): value for key, value in item.items()}

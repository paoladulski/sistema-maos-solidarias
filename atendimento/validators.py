import unicodedata

from django.core.exceptions import ValidationError


def normalizar_texto(valor):
    """Minúsculas e sem acentos, para buscas tolerantes ("claudia" acha "Cláudia")."""
    sem_acento = unicodedata.normalize("NFKD", valor or "").encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


def somente_digitos(valor):
    return "".join(c for c in (valor or "") if c.isdigit())


def _digito_verificador(digitos):
    peso_inicial = len(digitos) + 1
    soma = sum(int(d) * (peso_inicial - i) for i, d in enumerate(digitos))
    resto = (soma * 10) % 11
    return 0 if resto == 10 else resto


def cpf_valido(valor):
    cpf = somente_digitos(valor)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    primeiro = _digito_verificador(cpf[:9])
    segundo = _digito_verificador(cpf[:9] + str(primeiro))
    return cpf[-2:] == f"{primeiro}{segundo}"


def validar_cpf(valor):
    if not cpf_valido(valor):
        raise ValidationError("CPF inválido. Confira os números digitados.")


def formatar_cpf(valor):
    cpf = somente_digitos(valor)
    if len(cpf) != 11:
        return valor
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"

"""Google Sheets — odczyt i zapis danych z arkuszy Google.

Używa tych samych credentials co Google Ads API (ten sam client_id + refresh_token).
Wymaga włączonego Google Sheets API w Google Cloud Console.
"""

from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from bdos.core.registry import Registry

_SCOPE_ERROR_MSG = """\
Google Sheets API nie ma dostępu. Prawdopodobnie Twój refresh token \
nie zawiera uprawnienia do Sheets.

Jak naprawić:
1. Włącz Google Sheets API w Google Cloud Console (ten sam projekt co Google Ads)
2. Wygeneruj nowy refresh token z dodatkowym scope: \
https://www.googleapis.com/auth/spreadsheets
   (scope Google Ads zostaw — potrzebujesz obu)
3. Podmień refresh_token w ~/.bdos/credentials.yaml
"""


def _execute(request):
    """Wykonaj request do Sheets API z czytelnym błędem przy braku scope'a."""
    try:
        return request.execute()
    except HttpError as exc:
        if exc.resp.status in (403, 401):
            raise PermissionError(_SCOPE_ERROR_MSG) from exc
        raise


def _build_sheets_service(reg: Registry):
    """Zbuduj Google Sheets API service z istniejących credentials."""
    creds_data = reg.credentials
    creds = Credentials(
        token=None,
        refresh_token=creds_data.refresh_token,
        client_id=creds_data.client_id,
        client_secret=creds_data.client_secret,
        token_uri="https://oauth2.googleapis.com/token",
    )
    return build("sheets", "v4", credentials=creds)


def read_sheet(
    spreadsheet_id: str,
    cell_range: str,
    reg: Registry,
) -> list[list]:
    """Pobierz dane z arkusza Google Sheets.

    Args:
        spreadsheet_id: ID arkusza (z URL-a).
        cell_range: Zakres danych, np. "Arkusz1!A:Z" lub "Sheet1!A1:D10".
        reg: Registry z credentials.

    Returns:
        Lista wierszy (każdy wiersz = lista wartości).
    """
    service = _build_sheets_service(reg)
    result = _execute(
        service.spreadsheets()
        .values()
        .get(spreadsheetId=spreadsheet_id, range=cell_range)
    )
    return result.get("values", [])


def read_sheet_as_dicts(
    spreadsheet_id: str,
    cell_range: str,
    reg: Registry,
) -> list[dict[str, Any]]:
    """Pobierz dane z arkusza — pierwszy wiersz jako nagłówki → list[dict].

    Args:
        spreadsheet_id: ID arkusza (z URL-a).
        cell_range: Zakres danych, np. "Aktualne ceny!A:Z".
        reg: Registry z credentials.

    Returns:
        Lista słowników {nagłówek: wartość} dla każdego wiersza.
    """
    rows = read_sheet(spreadsheet_id, cell_range, reg)
    if len(rows) < 2:
        return []
    headers = rows[0]
    return [
        {headers[i]: (row[i] if i < len(row) else "") for i in range(len(headers))}
        for row in rows[1:]
    ]


def write_sheet(
    spreadsheet_id: str,
    cell_range: str,
    values: list[list],
    reg: Registry,
) -> dict:
    """Zapisz dane do arkusza (nadpisuje istniejące).

    Args:
        spreadsheet_id: ID arkusza.
        cell_range: Zakres docelowy, np. "Arkusz1!A1".
        values: Dane do zapisania — lista wierszy.
        reg: Registry z credentials.

    Returns:
        Odpowiedź API z informacją o zapisanych komórkach.
    """
    service = _build_sheets_service(reg)
    result = _execute(
        service.spreadsheets()
        .values()
        .update(
            spreadsheetId=spreadsheet_id,
            range=cell_range,
            valueInputOption="USER_ENTERED",
            body={"values": values},
        )
    )
    return result


def append_sheet(
    spreadsheet_id: str,
    cell_range: str,
    values: list[list],
    reg: Registry,
) -> dict:
    """Dopisz wiersze na koniec arkusza.

    Args:
        spreadsheet_id: ID arkusza.
        cell_range: Zakres (tabela), np. "Arkusz1!A:Z".
        values: Wiersze do dopisania.
        reg: Registry z credentials.

    Returns:
        Odpowiedź API z informacją o dopisanych komórkach.
    """
    service = _build_sheets_service(reg)
    result = _execute(
        service.spreadsheets()
        .values()
        .append(
            spreadsheetId=spreadsheet_id,
            range=cell_range,
            valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS",
            body={"values": values},
        )
    )
    return result

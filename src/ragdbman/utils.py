# SPDX-FileCopyrightText: 2026 Bela Istvan MIHALIK
# SPDX-License-Identifier: Apache-2.0

from dateutil.parser import parse
from datetime import datetime
from typing import Optional

def safe_parse_date(date_string: str) -> Optional[datetime]:
    """
    Attempts to parse a date string using robust date parsing library.

    Args:
        date_string: The string suspected to contain a date.

    Returns:
        A datetime object if successful, otherwise None.
    """
    if not date_string:
        return None
    try:
        # dateutil.parser.parse is highly flexible and handles most common formats.
        dt = parse(date_string)
        return dt
    except ValueError:
        # If parsing fails, it's not a date we can handle.
        return None
    except OverflowError:
        # Handle dates outside standard datetime range.
        return None

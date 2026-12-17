#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Bela Istvan MIHALIK
# SPDX-License-Identifier: Apache-2.0

"""List all extracted key-values (facts) from a ragdbman SQLite database.

Shows dates, prices, brands, materials, and other metadata fields extracted
from chunks in the database.

Usage:
    python list_keyvalues.py <database_path> [--limit N]
"""

import argparse
import sqlite3
import sys
import json
from collections import Counter
from pathlib import Path


def discover_columns(conn, table_name):
    """Discover all columns in a table, handling various SQLite driver behaviors."""
    try:
        cursor = conn.execute(f"PRAGMA table_info({table_name})")
        columns_info = cursor.fetchall()
        column_names = [col[1] for col in columns_info] if columns_info else []
        return column_names
    except Exception as e:
        print(f"Warning: Could not read schema for {table_name}: {e}", file=sys.stderr)
        return []


def fetch_fields(conn):
    """Fetch field type names and aliases from metadata_fields table."""
    available_columns = discover_columns(conn, 'metadata_fields')
    
    # Map common column name variations
    if 'aliases_json' in available_columns:
        alias_col = 'aliases_json'
    elif 'aliases' in available_columns:
        alias_col = 'aliases'
    else:
        alias_col = None
    
    cursor = conn.execute("""
        SELECT canonical_name, value_type, NULL as aliases_json
        FROM metadata_fields
        ORDER BY canonical_name
    """)
    
    fields = {}
    for row in cursor.fetchall():
        name, value_type, aliases_json = row
        
        # Parse JSON array from database (may be NULL/None)
        if alias_col and aliases_json is not None:
            try:
                aliases = json.loads(aliases_json)
            except (json.JSONDecodeError, TypeError):
                aliases = []
        else:
            aliases = []
        
        fields[name] = {
            "display_name": name.replace("_", " ").title(),
            "value_type": value_type or "string",
            "aliases": aliases,
        }
    return fields


def fetch_keyvalues(conn, fields=None):
    """Fetch extracted facts from chunk_numeric_values with field metadata."""
    
    # Dynamically discover columns in chunk_numeric_values
    available_columns = discover_columns(conn, 'chunk_numeric_values')
    
    # Identify which columns we have and build our SELECT dynamically
    must_have_cols = ['id', 'field_id', 'raw_value']  # These should always exist
    optional_cols = [
        'chunk_id', 'source_id', 'kind', 
        'normalized_number', 'normalized_date_utc', 
        'currency_code', 'unit', 'confidence', 'created_at'
    ]
    
    available_columns_set = set(available_columns)
    selected_column_names = []
    
    # Always include required columns
    for col in must_have_cols:
        if col in available_columns_set:
            selected_column_names.append(f"cv.{col}")
    
    # Include optional columns that exist
    for col in optional_cols:
        if col in available_columns_set:
            selected_column_names.append(f"cv.{col}")
    
    if not selected_column_names:
        print("ERROR: No usable columns found in chunk_numeric_values!", file=sys.stderr)
        return []
    
    # Build ORDER BY - prefer created_at but fall back to id
    order_by = "cv.id"
    if 'created_at' in available_columns_set:
        order_by = "cv.created_at"
    
    query = f"""
        SELECT {', '.join(selected_column_names)}
        FROM chunk_numeric_values cv
        LEFT JOIN metadata_fields mf ON cv.field_id = mf.id
        ORDER BY {order_by} DESC
    """
    
    cursor = conn.execute(query)
    column_headers = [desc[0] for desc in cursor.description]
    
    rows = []
    field_cache = {}
    
    # Build a mapping from column name to index
    col_index_map = {header: i for i, header in enumerate(column_headers)}
    
    for row_tuple in cursor.fetchall():
        row_dict = {}
        
        # Map tuple values to dictionary by column name
        for col_name, col_idx in col_index_map.items():
            row_dict[col_name] = row_tuple[col_idx]
        
        id_ = row_dict.get('id', '')
        field_id = row_dict.get('field_id', '')
        kind = row_dict.get('kind', 'string')
        raw_value = row_dict.get('raw_value', '')
        normalized_number = row_dict.get('normalized_number')
        normalized_date_utc = row_dict.get('normalized_date_utc')
        currency_code = row_dict.get('currency_code')
        unit = row_dict.get('unit')
        confidence = row_dict.get('confidence')
        created_at = row_dict.get('created_at')
        
        # Cache field names by field_id to avoid repeated JOINs (optimization)
        if field_id and field_id not in field_cache:
            field_row = conn.execute(
                "SELECT canonical_name FROM metadata_fields WHERE id=?",
                (field_id,)
            ).fetchone()
            field_name = field_row[0] if field_row else f"_field_{field_id}"
            field_cache[field_id] = field_name
        
        # Build result record with both raw value and typed display name
        record = {
            "id": id_,
            "chunk_id": row_dict.get('chunk_id', ''),
            "source_id": row_dict.get('source_id', ''),
            "field_name": field_cache[field_id] if field_id else 'unknown',
            "kind": kind or "string",  # default to string if null
            "raw_value": raw_value or "",
            "normalized_number": normalized_number,
            "normalized_date_utc": normalized_date_utc,
            "currency_code": currency_code or None,
            "unit": unit or None,
            "confidence": confidence,
            "created_at": created_at,
        }
        
        # Add field metadata if available
        field_info = fields.get(record["field_name"], {}) if fields else {}
        record["value_type"] = field_info.get("value_type", record["kind"])
        record["display_name"] = field_info.get("display_name", record["field_name"])
        record["aliases"] = field_info.get("aliases", [])
        
        rows.append(record)
    
    # Apply limit if requested - will be done in main()
    return rows


def format_value(record, field_type, unit=None, currency_code=None):
    """Format a raw value with type information."""
    value = record.get("raw_value")
    
    if value is None or value == "":
        return "(none)"
    
    # Handle dates
    if isinstance(value, str) and ("T" in value or "Z" in value):
        return f"[date] {value}"
    
    # Handle currency
    if currency_code:
        try:
            num_val = float(value)
            symbol = {"USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥"}.get(currency_code, "")
            return f"[currency] {currency_code}: {num_val:.2f} {symbol}" if symbol else f"[currency] {currency_code}: {num_val:.0f}"
        except ValueError:
            pass
    
    # Handle numbers with units
    if unit and value.replace(".", "").replace(",", "").isdigit():
        try:
            num_val = float(value)
            unit_str = unit.upper()
            if unit.lower() in ["kg", "g", "lb", "oz", "tonne"]:
                return f"[weight] {num_val:.2f} {unit_str}"
            elif unit.lower() in ["mm", "cm", "m", "in", "ft", "yd", "km", "mi"]:
                return f"[dimension] {num_val:.2f} {unit_str}"
            elif unit.lower() in ["ml", "l", "liter", "gal", "qt", "pt"]:
                return f"[volume] {num_val:.2f} {unit_str}"
        except ValueError:
            pass
    
    # Simple string display
    if isinstance(value, str):
        value = value.strip('"')  # Remove potential SQL quote artifacts
    
    return str(value)


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="list_keyvalues.py",
        description="List extracted key-values (dates, prices, brands, materials, etc.) from a ragdbman database."
    )
    parser.add_argument(
        "database",
        type=Path,
        help="Path to the SQLite database file"
    )
    parser.add_argument(
        "-l", "--limit",
        type=int,
        default=None,
        help="Maximum number of records to display (default: all)"
    )
    
    args = parser.parse_args()
    
    if not args.database.exists():
        print(f"Error: Database file not found: {args.database}", file=sys.stderr)
        return 1
    
    try:
        conn = sqlite3.connect(str(args.database))
        fields = fetch_fields(conn)
        rows = fetch_keyvalues(conn, fields)  # Pass fields to fetch_keyvalues
        
        if not rows:
            print("No extracted key-values found.")
            return 0
        
        # Print column headers
        print(f"{'ID':<10} {'Field Name':<25} {'Value Type':<10} {'Raw Value':<40} {'Confidence':<10}")
        print("-" * 95)
        
        for row in rows[:args.limit if args.limit else len(rows)]:
            raw = format_value(row, row["value_type"], row.get("unit"), row.get("currency_code"))
            confidence = f"{row['confidence']:.0%}" if row["confidence"] else "N/A"
            field_name = row["display_name"] or row["field_name"]
            
            print(f"{row['id']:<10} {field_name:<25} {row['value_type']:<10} {raw:<40} {confidence:<10}")
        
        print(f"\nTotal records: {len(rows)}")
        
        # Show field summary
        field_counts = Counter(row["field_name"] for row in rows)
        print("\nField distribution:")
        for field, count in sorted(field_counts.items()):
            print(f"  - {field}: {count} occurrences")
        
    finally:
        conn.close()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

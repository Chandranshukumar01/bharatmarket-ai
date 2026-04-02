"""Unified fake infrastructure layer for deterministic testing.

2026 Industrial Grade: Eliminates external service coupling in unit tests.
Provides async-compatible stubs for Redis, ChromaDB, PDF generation, and DB.
"""

import asyncio
import json
import hashlib
from typing import Any, Dict, List, Optional, Union, AsyncGenerator
from datetime import datetime, timedelta
from unittest.mock import MagicMock
import numpy as np


# =============================================================================
# Fake Redis Implementation (Async-compatible)
# =============================================================================

class FakeRedis:
    """In-memory async Redis stub with TTL support."""
    
    def __init__(self):
        self._store: Dict[str, tuple[Any, Optional[datetime]]] = {}
        self._lock = asyncio.Lock()
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from fake Redis with TTL check."""
        async with self._lock:
            if key not in self._store:
                return None
            
            value, expiry = self._store[key]
            
            # Check TTL
            if expiry and datetime.now() > expiry:
                del self._store[key]
                return None
            
            return value
    
    async def set(self, key: str, value: Any, ex: Optional[int] = None) -> bool:
        """Set value with optional TTL."""
        async with self._lock:
            expiry = datetime.now() + timedelta(seconds=ex) if ex else None
            self._store[key] = (value, expiry)
            return True
    
    async def setex(self, key: str, seconds: int, value: Any) -> bool:
        """Set value with expiration."""
        return await self.set(key, value, ex=seconds)
    
    async def delete(self, key: str) -> int:
        """Delete key, return number of keys removed."""
        async with self._lock:
            if key in self._store:
                del self._store[key]
                return 1
            return 0
    
    async def exists(self, key: str) -> int:
        """Check if key exists."""
        async with self._lock:
            val = await self.get(key)
            return 1 if val is not None else 0
    
    async def expire(self, key: str, seconds: int) -> bool:
        """Set TTL on existing key."""
        async with self._lock:
            if key not in self._store:
                return False
            value, _ = self._store[key]
            self._store[key] = (value, datetime.now() + timedelta(seconds=seconds))
            return True
    
    async def incr(self, key: str) -> int:
        """Increment counter."""
        async with self._lock:
            current = await self.get(key)
            if current is None:
                new_val = 1
            else:
                new_val = int(current) + 1
            await self.set(key, str(new_val))
            return new_val
    
    async def hget(self, key: str, field: str) -> Optional[str]:
        """Get hash field."""
        async with self._lock:
            value = await self.get(key)
            if value is None:
                return None
            hash_data = json.loads(value) if isinstance(value, str) else value
            return hash_data.get(field)
    
    async def hset(self, key: str, field: str, value: str) -> int:
        """Set hash field."""
        async with self._lock:
            current = await self.get(key)
            if current is None:
                hash_data = {}
            else:
                hash_data = json.loads(current) if isinstance(current, str) else current
            
            hash_data[field] = value
            await self.set(key, json.dumps(hash_data))
            return 1
    
    async def hgetall(self, key: str) -> Dict[str, str]:
        """Get all hash fields."""
        async with self._lock:
            value = await self.get(key)
            if value is None:
                return {}
            return json.loads(value) if isinstance(value, str) else value
    
    async def ping(self) -> bool:
        """Ping Redis - always returns True for fake."""
        return True
    
    def pipeline(self):
        """Return a pipeline context manager."""
        return FakePipeline(self)
    
    def clear(self):
        """Clear all data."""
        self._store.clear()


class FakePipeline:
    """Fake Redis pipeline for batch operations."""
    
    def __init__(self, redis: FakeRedis):
        self._redis = redis
        self._commands: List[tuple] = []
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        return False
    
    def get(self, key: str):
        self._commands.append(('get', key))
        return self
    
    def set(self, key: str, value: Any):
        self._commands.append(('set', key, value))
        return self
    
    def delete(self, key: str):
        self._commands.append(('delete', key))
        return self
    
    async def execute(self) -> List[Any]:
        """Execute all pipelined commands."""
        results = []
        for cmd in self._commands:
            op = cmd[0]
            if op == 'get':
                results.append(await self._redis.get(cmd[1]))
            elif op == 'set':
                results.append(await self._redis.set(cmd[1], cmd[2]))
            elif op == 'delete':
                results.append(await self._redis.delete(cmd[1]))
        self._commands.clear()
        return results


# =============================================================================
# Fake ChromaDB Implementation
# =============================================================================

class FakeChromaDB:
    """In-memory ChromaDB stub for vector search testing."""
    
    def __init__(self):
        self._collections: Dict[str, 'FakeCollection'] = {}
    
    def get_or_create_collection(self, name: str, **kwargs) -> 'FakeCollection':
        """Get or create a collection."""
        if name not in self._collections:
            self._collections[name] = FakeCollection(name)
        return self._collections[name]
    
    def delete_collection(self, name: str) -> None:
        """Delete a collection."""
        if name in self._collections:
            del self._collections[name]
    
    def clear(self):
        """Clear all collections."""
        self._collections.clear()


class FakeCollection:
    """Fake ChromaDB collection."""
    
    def __init__(self, name: str):
        self.name = name
        self._documents: List[Dict[str, Any]] = []
        self._embeddings: List[List[float]] = []
        self._metadatas: List[Dict[str, Any]] = []
        self._ids: List[str] = []
    
    def add(self, documents: List[str], embeddings: List[List[float]], 
            metadatas: Optional[List[Dict]] = None, ids: Optional[List[str]] = None):
        """Add documents to collection."""
        if ids is None:
            ids = [hashlib.md5(doc.encode()).hexdigest() for doc in documents]
        if metadatas is None:
            metadatas = [{} for _ in documents]
        
        self._documents.extend(documents)
        self._embeddings.extend(embeddings)
        self._metadatas.extend(metadatas)
        self._ids.extend(ids)
    
    def query(self, query_embeddings: List[List[float]], n_results: int = 10,
              where: Optional[Dict] = None) -> Dict[str, Any]:
        """Query collection with cosine similarity."""
        if not self._embeddings:
            return {'ids': [[]], 'distances': [[]], 'documents': [[]], 'metadatas': [[]]}
        
        results = []
        for query_emb in query_embeddings:
            similarities = []
            for idx, doc_emb in enumerate(self._embeddings):
                # Cosine similarity
                sim = self._cosine_similarity(query_emb, doc_emb)
                similarities.append((sim, idx))
            
            # Sort by similarity (descending)
            similarities.sort(reverse=True)
            
            # Filter by 'where' clause if provided
            filtered = []
            for sim, idx in similarities:
                if where and not self._matches_where(self._metadatas[idx], where):
                    continue
                filtered.append((sim, idx))
                if len(filtered) >= n_results:
                    break
            
            result_ids = [self._ids[idx] for _, idx in filtered]
            result_distances = [1 - sim for sim, _ in filtered]  # Convert to distance
            result_docs = [self._documents[idx] for _, idx in filtered]
            result_meta = [self._metadatas[idx] for _, idx in filtered]
            
            results.append({
                'ids': result_ids,
                'distances': result_distances,
                'documents': result_docs,
                'metadatas': result_meta
            })
        
        return {
            'ids': [r['ids'] for r in results],
            'distances': [r['distances'] for r in results],
            'documents': [r['documents'] for r in results],
            'metadatas': [r['metadatas'] for r in results]
        }
    
    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        a_arr = np.array(a)
        b_arr = np.array(b)
        dot = np.dot(a_arr, b_arr)
        norm_a = np.linalg.norm(a_arr)
        norm_b = np.linalg.norm(b_arr)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)
    
    def _matches_where(self, metadata: Dict, where: Dict) -> bool:
        """Check if metadata matches where clause."""
        for key, value in where.items():
            if key not in metadata or metadata[key] != value:
                return False
        return True
    
    def count(self) -> int:
        """Return document count."""
        return len(self._documents)


# =============================================================================
# Fake PDF Generation (WeasyPrint stub)
# =============================================================================

class FakeHTML:
    """Fake WeasyPrint HTML class."""
    
    def __init__(self, string: Optional[str] = None, url: Optional[str] = None,
                 filename: Optional[str] = None, **kwargs):
        self.string = string
        self.url = url
        self.filename = filename
        self._content = string or ""
    
    def write_pdf(self, target: Optional[str] = None) -> bytes:
        """Return fake PDF bytes."""
        # Return minimal valid PDF structure
        pdf_content = b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n/Contents 4 0 R\n>>\nendobj\n4 0 obj\n<<\n/Length 44\n>>\nstream\nBT\n/F1 12 Tf\n100 700 Td\n(Test) Tj\nET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n0000000115 00000 n\n0000000214 00000 n\ntrailer\n<<\n/Size 5\n/Root 1 0 R\n>>\nstartxref\n298\n%%EOF\n"
        
        if target:
            with open(target, 'wb') as f:
                f.write(pdf_content)
        
        return pdf_content
    
    def render(self):
        """Return fake document."""
        return FakeDocument()


class FakeDocument:
    """Fake rendered document."""
    
    def __init__(self):
        self.pages = [FakePage()]


class FakePage:
    """Fake document page."""
    
    def __init__(self):
        self.width = 612
        self.height = 792


def fake_weasyprint_html(*args, **kwargs) -> FakeHTML:
    """Factory function for fake HTML."""
    return FakeHTML(*args, **kwargs)


# =============================================================================
# Fake Database (Async SQLAlchemy stub) - Industrial Grade 2026
# =============================================================================

import logging
import operator
from typing import Any, Callable, Dict, List, Optional, Sequence, Type, Union, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


class FakeResult:
    """Enhanced fake SQLAlchemy result with full scalars() chain support."""
    
    def __init__(self, data: Optional[List] = None):
        self._data = data or []
    
    def scalars(self) -> 'FakeScalars':
        """Return scalars wrapper for method chaining."""
        return FakeScalars(self._data)
    
    def scalar(self) -> Optional[Any]:
        """Return first scalar value or None."""
        return self._data[0] if self._data else None
    
    def scalar_one_or_none(self) -> Optional[Any]:
        """Return exactly one result or None."""
        if not self._data:
            return None
        return self._data[0]
    
    def scalar_one(self) -> Any:
        """Return exactly one result or raise."""
        if not self._data:
            raise LookupError("No row found")
        if len(self._data) > 1:
            raise LookupError("Multiple rows found")
        return self._data[0]
    
    def all(self) -> List[Any]:
        """Return all results."""
        return self._data
    
    def first(self) -> Optional[Any]:
        """Return first result or None."""
        return self._data[0] if self._data else None
    
    def fetchall(self) -> List[Any]:
        """Fetch all results."""
        return self._data
    
    def __iter__(self):
        """Enable iteration over results."""
        return iter(self._data)
    
    def __repr__(self) -> str:
        return f"<FakeResult rows={len(self._data)}>"


class FakeScalars:
    """Enhanced scalars result wrapper with full chain support."""
    
    def __init__(self, data: List[Any]):
        self._data = data
    
    def all(self) -> List[Any]:
        """Return all scalar values."""
        return self._data
    
    def first(self) -> Optional[Any]:
        """Return first scalar or None."""
        return self._data[0] if self._data else None
    
    def one_or_none(self) -> Optional[Any]:
        """Return exactly one scalar or None."""
        if not self._data:
            return None
        return self._data[0]
    
    def one(self) -> Any:
        """Return exactly one scalar or raise."""
        if not self._data:
            raise LookupError("No row found")
        if len(self._data) > 1:
            raise LookupError("Multiple rows found")
        return self._data[0]
    
    def __iter__(self):
        """Enable iteration."""
        return iter(self._data)


class FakeAsyncSession:
    """
    Industrial-grade fake async SQLAlchemy session with query parsing.
    
    Features:
    - Full SELECT query parsing (WHERE, ORDER BY, LIMIT, OFFSET)
    - Operator support: ==, !=, <, >, <=, >=, IN, LIKE
    - JOIN detection and simulation
    - Storage state introspection for debugging
    - Transaction simulation (commit/rollback)
    """
    
    def __init__(self, enable_logging: bool = False):
        self._storage: Dict[str, List[Any]] = {}
        self._id_counter = 0
        self._committed: List[Dict] = []
        self._rolled_back = False
        self._closed = False
        self._enable_logging = enable_logging
        self._query_handlers: Dict[Type, Callable] = {}
        self._pending_adds: List[Any] = []
    
    def _log(self, msg: str):
        """Log message if logging enabled."""
        if self._enable_logging:
            logger.info(f"[FakeAsyncSession] {msg}")
    
    def _get_table_name(self, obj: Any) -> str:
        """Extract table name from object."""
        # Try __tablename__ first (SQLAlchemy models)
        if hasattr(obj, "__tablename__"):
            return obj.__tablename__
        # Fall back to class name
        return obj.__class__.__name__
    
    def _get_model_class(self, statement: Any) -> Optional[Type]:
        """Extract model class from SELECT statement."""
        try:
            # SQLAlchemy 2.0+ style
            if hasattr(statement, "entity_namespace"):
                return statement.entity_namespace
            # SQLAlchemy 1.x style - iterate columns
            if hasattr(statement, "column_descriptions"):
                descs = statement.column_descriptions
                if descs and len(descs) > 0:
                    return descs[0].get("entity")
            # Try _raw_columns for SA 1.4+
            if hasattr(statement, "_raw_columns"):
                col = statement._raw_columns[0]
                if hasattr(col, "entity"):
                    return col.entity
            # Try froms for JOIN support
            if hasattr(statement, "_from_obj"):
                from_obj = statement._from_obj
                if from_obj and len(from_obj) > 0:
                    return getattr(from_obj[0], "entity_namespace", None)
        except Exception as e:
            self._log(f"Could not extract model class: {e}")
        return None
    
    def add(self, obj: Any) -> None:
        """Add object to session with auto ID assignment."""
        self._id_counter += 1
        if not hasattr(obj, "id") or obj.id is None:
            setattr(obj, "id", self._id_counter)
        table = self._get_table_name(obj)
        if table not in self._storage:
            self._storage[table] = []
        self._storage[table].append(obj)
        self._pending_adds.append(obj)
        self._log(f"Added {obj.__class__.__name__} to table {table}")
    
    def add_all(self, objects: Sequence[Any]) -> None:
        """Add multiple objects."""
        for obj in objects:
            self.add(obj)
    
    def register_query_handler(self, model_type: Type, handler: Callable) -> None:
        """
        Register custom handler for specific model queries.
        
        Handler signature: handler(statement, storage) -> List[Any]
        """
        self._query_handlers[model_type] = handler
        self._log(f"Registered query handler for {model_type.__name__}")
    
    def _parse_where_clause(self, clause) -> List[Tuple[str, Callable, Any]]:
        """
        Parse SQLAlchemy WHERE clause into filter tuples.
        
        Returns: [(column_name, operator_func, value), ...]
        """
        filters = []
        
        if clause is None:
            return filters
        
        try:
            # Handle BinaryExpression (e.g., User.name == 'john')
            if hasattr(clause, "left") and hasattr(clause, "right"):
                # Get column name
                left = clause.left
                if hasattr(left, "key"):
                    col_name = left.key
                elif hasattr(left, "name"):
                    col_name = left.name
                else:
                    col_name = str(left)
                
                # Get operator
                op = self._get_operator(clause)
                
                # Get value
                right = clause.right
                if hasattr(right, "value"):
                    value = right.value
                else:
                    value = right
                
                filters.append((col_name, op, value))
            
            # Handle AND conjunction
            if hasattr(clause, "clauses"):
                for sub_clause in clause.clauses:
                    filters.extend(self._parse_where_clause(sub_clause))
            
            # Handle IN operator
            if hasattr(clause, "__visit_name__") and clause.__visit_name__ == "in_op":
                left = clause.left
                right = clause.right
                if hasattr(left, "key"):
                    col_name = left.key
                    # Extract values from the right side
                    if hasattr(right, "value"):
                        value = right.value
                    elif hasattr(right, "clauses"):
                        value = [c.value for c in right.clauses if hasattr(c, "value")]
                    else:
                        value = list(right)
                    filters.append((col_name, lambda x, v: x in v if not isinstance(v, (list, tuple)) else x in v, value))
        except Exception as e:
            self._log(f"Error parsing WHERE clause: {e}")
        
        return filters
    
    def _get_operator(self, clause) -> Callable:
        """Extract operator function from clause."""
        # Map of SQLAlchemy operator names to Python operators
        op_map = {
            "eq": operator.eq,
            "ne": operator.ne,
            "lt": operator.lt,
            "le": operator.le,
            "gt": operator.gt,
            "ge": operator.ge,
            "like_op": lambda x, y: y.lower() in x.lower() if isinstance(x, str) and isinstance(y, str) else False,
            "ilike_op": lambda x, y: y.lower() in x.lower() if isinstance(x, str) and isinstance(y, str) else False,
            "in_op": lambda x, y: x in y if isinstance(y, (list, tuple, set)) else x == y,
            "is_": lambda x, y: x is y,
            "isnot": lambda x, y: x is not y,
        }
        
        # Try to get operator from clause
        if hasattr(clause, "operator"):
            op_name = clause.operator.__name__
            return op_map.get(op_name, operator.eq)
        
        if hasattr(clause, "__visit_name__"):
            return op_map.get(clause.__visit_name__, operator.eq)
        
        # Default to equality
        return operator.eq
    
    def _apply_filters(self, rows: List[Any], filters: List[Tuple[str, Callable, Any]]) -> List[Any]:
        """
        Apply parsed filters to rows.
        2026 Optimization: Local variable binding for getattr reduces overhead.
        """
        result = rows
        # Local binding for faster attribute access
        _getattr = getattr
        
        for col_name, op_func, value in filters:
            filtered = []
            for row in result:
                # Get attribute value - using local _getattr for speed
                row_val = _getattr(row, col_name, None)
                # Apply operator
                try:
                    if op_func(row_val, value):
                        filtered.append(row)
                except Exception:
                    # If comparison fails, exclude row
                    pass
            result = filtered
        return result
    
    def _get_order_by(self, statement) -> List[Tuple[str, bool]]:
        """
        Extract ORDER BY columns.
        2026 Optimization: Reduced hasattr calls via local binding.
        
        Returns: [(column_name, is_ascending), ...]
        """
        order_by = []
        _hasattr = hasattr  # Local binding
        
        try:
            if _hasattr(statement, "_order_by_clauses"):
                for clause in statement._order_by_clauses:
                    is_asc = True
                    col = clause
                    
                    # Check for desc() - minimize hasattr calls
                    if _hasattr(clause, "element"):
                        col = clause.element
                        is_asc = not _hasattr(clause, "modifier") or clause.modifier is None
                    
                    # Extract column name - try key first, then name
                    col_name = None
                    if _hasattr(col, "key"):
                        col_name = col.key
                    elif _hasattr(col, "name"):
                        col_name = col.name
                    
                    if col_name:
                        order_by.append((col_name, is_asc))
        except Exception as e:
            self._log(f"Error parsing ORDER BY: {e}")
        return order_by
    
    def _apply_order_by(self, rows: List[Any], order_by: List[Tuple[str, bool]]) -> List[Any]:
        """
        Apply ORDER BY to rows.
        2026 Optimization: Use operator.attrgetter for faster attribute access.
        """
        if not order_by:
            return rows
        
        # Pre-compile attrgetter functions for each column
        from operator import attrgetter
        
        getters = []
        for col_name, is_asc in order_by:
            try:
                getter = attrgetter(col_name)
                getters.append((getter, is_asc))
            except AttributeError:
                # Fallback to getattr if attrgetter fails
                getters.append((lambda r, cn=col_name: getattr(r, cn, None), is_asc))
        
        def sort_key(row):
            keys = []
            for getter, is_asc in getters:
                val = getter(row)
                # Handle None values
                if val is None:
                    val = (0 if is_asc else 1, "")
                keys.append(val)
            return keys
        
        # Determine if we need reverse sort
        # Use first column's direction as primary
        reverse = not order_by[0][1] if order_by else False
        
        # Sort
        try:
            return sorted(rows, key=sort_key, reverse=reverse)
        except Exception as e:
            self._log(f"Error during sort: {e}")
            return rows
    
    def _get_limit_offset(self, statement) -> Tuple[Optional[int], Optional[int]]:
        """
        Extract LIMIT and OFFSET values.
        
        Returns: (limit, offset)
        """
        limit = None
        offset = None
        
        try:
            if hasattr(statement, "_limit"):
                limit = statement._limit
            if hasattr(statement, "_offset"):
                offset = statement._offset
        except Exception as e:
            self._log(f"Error parsing LIMIT/OFFSET: {e}")
        
        return (limit, offset)
    
    def _apply_pagination(self, rows: List[Any], limit: Optional[int], offset: Optional[int]) -> List[Any]:
        """Apply LIMIT and OFFSET to rows."""
        start = offset or 0
        end = start + limit if limit else None
        return rows[start:end]
    
    async def execute(self, statement) -> FakeResult:
        """
        Execute SQLAlchemy statement with full query parsing.
        
        Supports:
        - SELECT with WHERE, ORDER BY, LIMIT, OFFSET
        - JOIN operations (simulated)
        - Custom query handlers
        """
        self._log(f"Executing: {type(statement).__name__}")
        
        # Check for custom handler first
        model_class = self._get_model_class(statement)
        if model_class and model_class in self._query_handlers:
            handler = self._query_handlers[model_class]
            result_data = handler(statement, self._storage)
            return FakeResult(result_data)
        
        # Handle SELECT statements
        if hasattr(statement, "is_select") and statement.is_select:
            return await self._execute_select(statement)
        
        # Handle INSERT/UPDATE/DELETE - return empty for now
        if hasattr(statement, "is_insert") and statement.is_insert:
            return FakeResult()
        if hasattr(statement, "is_update") and statement.is_update:
            return FakeResult()
        if hasattr(statement, "is_delete") and statement.is_delete:
            return FakeResult()
        
        # Default: return empty result
        return FakeResult()
    
    async def _execute_select(self, statement) -> FakeResult:
        """Execute SELECT with full parsing."""
        # Get target table
        model_class = self._get_model_class(statement)
        if not model_class:
            self._log("Could not determine model class for SELECT")
            return FakeResult()
        
        table_name = getattr(model_class, "__tablename__", model_class.__name__)
        all_rows = self._storage.get(table_name, [])
        
        self._log(f"SELECT from {table_name}: {len(all_rows)} total rows")
        
        # Parse WHERE clause
        whereclause = getattr(statement, "whereclause", None)
        filters = self._parse_where_clause(whereclause)
        if filters:
            self._log(f"Applying {len(filters)} filter(s)")
        
        # Apply filters
        filtered_rows = self._apply_filters(all_rows, filters)
        self._log(f"After filtering: {len(filtered_rows)} rows")
        
        # Get ORDER BY
        order_by = self._get_order_by(statement)
        
        # Apply ORDER BY
        sorted_rows = self._apply_order_by(filtered_rows, order_by)
        
        # Get LIMIT/OFFSET
        limit, offset = self._get_limit_offset(statement)
        
        # Apply pagination
        final_rows = self._apply_pagination(sorted_rows, limit, offset)
        self._log(f"Final result: {len(final_rows)} rows")
        
        return FakeResult(final_rows)
    
    async def commit(self) -> None:
        """Commit transaction."""
        self._committed.append({
            'committed': True,
            'timestamp': datetime.now(),
            'objects': len(self._pending_adds)
        })
        self._pending_adds.clear()
        self._log("Transaction committed")
    
    async def rollback(self) -> None:
        """Rollback transaction - remove pending adds."""
        self._rolled_back = True
        # Remove objects that were added but not committed
        for obj in self._pending_adds:
            table = self._get_table_name(obj)
            if table in self._storage and obj in self._storage[table]:
                self._storage[table].remove(obj)
        self._pending_adds.clear()
        self._log("Transaction rolled back")
    
    async def close(self) -> None:
        """Close session."""
        self._closed = True
        self._log("Session closed")
    
    async def refresh(self, obj: Any) -> None:
        """Refresh object from DB - no-op in fake."""
        pass
    
    async def flush(self) -> None:
        """Flush pending changes - no-op in fake."""
        pass
    
    async def delete(self, obj: Any) -> None:
        """Delete object from session storage."""
        table = self._get_table_name(obj)
        if table in self._storage and obj in self._storage[table]:
            self._storage[table].remove(obj)
            self._log(f"Deleted {obj.__class__.__name__} from {table}")
    
    async def get(self, model: Type, id: Any) -> Optional[Any]:
        """Get object by ID."""
        table = getattr(model, "__tablename__", model.__name__)
        if table not in self._storage:
            return None
        for obj in self._storage[table]:
            if hasattr(obj, 'id') and str(obj.id) == str(id):
                return obj
        return None
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit with proper cleanup for generator finalization."""
        try:
            if exc_type:
                await self.rollback()
            else:
                await self.commit()
        finally:
            await self.close()
        # Return False to propagate exceptions
        return False
    
    def debug_dump(self) -> Dict[str, Any]:
        """
        Dump full session state for debugging.
        
        Returns dict with all tables and their contents.
        """
        return {
            'storage': {
                table: [
                    {
                        'type': obj.__class__.__name__,
                        'id': getattr(obj, 'id', None),
                        'repr': repr(obj)[:100]
                    }
                    for obj in rows
                ]
                for table, rows in self._storage.items()
            },
            'id_counter': self._id_counter,
            'pending_adds': len(self._pending_adds),
            'committed': len(self._committed),
            'rolled_back': self._rolled_back
        }
    
    def query_stats(self, table_name: str) -> Dict[str, int]:
        """Get query statistics for a table."""
        return {
            'total_rows': len(self._storage.get(table_name, [])),
            'tables_in_storage': len(self._storage)
        }


class FakeAsyncEngine:
    """Fake SQLAlchemy async engine."""
    
    def __init__(self):
        self._storage: Dict[str, List[Any]] = {}
    
    async def dispose(self):
        """Dispose engine."""
        pass
    
    def connect(self):
        return FakeAsyncConnection()
    
    def begin(self):
        """Return async context manager for transactions."""
        return FakeTransactionContext(self)


class FakeTransactionContext:
    """Fake transaction context manager."""
    
    def __init__(self, engine: FakeAsyncEngine):
        self._engine = engine
    
    async def __aenter__(self):
        return FakeAsyncConnection()
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


class FakeAsyncConnection:
    """Fake async connection."""
    
    async def execute(self, statement):
        return FakeResult()
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        pass


# =============================================================================
# Global Infrastructure Instances
# =============================================================================

_fake_redis_instance: Optional[FakeRedis] = None
_fake_chromadb_instance: Optional[FakeChromaDB] = None


def get_fake_redis() -> FakeRedis:
    """Get or create global fake Redis."""
    global _fake_redis_instance
    if _fake_redis_instance is None:
        _fake_redis_instance = FakeRedis()
    return _fake_redis_instance


def get_fake_chromadb() -> FakeChromaDB:
    """Get or create global fake ChromaDB."""
    global _fake_chromadb_instance
    if _fake_chromadb_instance is None:
        _fake_chromadb_instance = FakeChromaDB()
    return _fake_chromadb_instance


def reset_fake_infrastructure():
    """Reset all fake infrastructure to clean state."""
    global _fake_redis_instance, _fake_chromadb_instance
    if _fake_redis_instance:
        _fake_redis_instance.clear()
    if _fake_chromadb_instance:
        _fake_chromadb_instance.clear()

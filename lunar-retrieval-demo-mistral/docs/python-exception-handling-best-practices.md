# Python Exception Handling Best Practices

## Table of Contents

1. [Introduction](#introduction)
2. [Exception Hierarchy and Types](#exception-hierarchy-and-types)
3. [Basic Exception Handling Patterns](#basic-exception-handling-patterns)
4. [Best Practices for Try-Except Blocks](#best-practices-for-try-except-blocks)
5. [Exception Propagation and Chaining](#exception-propagation-and-chaining)
6. [Custom Exceptions](#custom-exceptions)
7. [Context Managers and Exception Safety](#context-managers-and-exception-safety)
8. [Logging and Exception Handling](#logging-and-exception-handling)
9. [Common Anti-Patterns](#common-anti-patterns)
10. [Performance Considerations](#performance-considerations)
11. [Testing Exception Handling](#testing-exception-handling)
12. [Real-World Examples](#real-world-examples)
13. [Resources and Further Reading](#resources-and-further-reading)

---

## Introduction

Exception handling is a critical aspect of writing robust, maintainable, and production-ready Python code. Proper exception handling allows your application to:

- Gracefully handle error conditions
- Provide meaningful error messages to users and developers
- Maintain application state consistency
- Enable proper cleanup of resources
- Improve debugging and troubleshooting capabilities

### The Zen of Python and Exceptions

```python
# EAFP: Easier to Ask for Forgiveness than Permission
# This is the Pythonic way to handle exceptions
```

Python follows the **EAFP** principle (Easier to Ask for Forgiveness than Permission) rather than **LBYL** (Look Before You Leap). This means you should attempt an operation and handle the exception if it fails, rather than checking preconditions first.

---

## Exception Hierarchy and Types

### Built-in Exception Hierarchy

```
BaseException
 ├── SystemExit
 ├── KeyboardInterrupt
 ├── GeneratorExit
 └── Exception
      ├── StopIteration
      ├── StopAsyncIteration
      ├── ArithmeticError
      │    ├── FloatingPointError
      │    ├── OverflowError
      │    └── ZeroDivisionError
      ├── AssertionError
      ├── AttributeError
      ├── BufferError
      ├── EOFError
      ├── ImportError
      │    └── ModuleNotFoundError
      ├── LookupError
      │    ├── IndexError
      │    └── KeyError
      ├── MemoryError
      ├── NameError
      ├── OSError
      │    ├── BlockingIOError
      │    ├── ChildProcessError
      │    ├── ConnectionError
      │    │    ├── BrokenPipeError
      │    │    ├── ConnectionAbortedError
      │    │    ├── ConnectionRefusedError
      │    │    └── ConnectionResetError
      │    ├── FileExistsError
      │    ├── FileNotFoundError
      │    ├── InterruptedError
      │    ├── IsADirectoryError
      │    ├── NotADirectoryError
      │    ├── PermissionError
      │    ├── ProcessLookupError
      │    └── TimeoutError
      ├── RuntimeError
      │    └── RecursionError
      ├── SyntaxError
      │    └── IndentationError
      │         └── TabError
      ├── SystemError
      ├── TypeError
      ├── ValueError
      │    └── UnicodeError
      │         ├── UnicodeDecodeError
      │         ├── UnicodeEncodeError
      │         └── UnicodeTranslateError
      └── Warning
           ├── DeprecationWarning
           ├── PendingDeprecationWarning
           ├── RuntimeWarning
           ├── SyntaxWarning
           ├── UserWarning
           ├── FutureWarning
           ├── ImportWarning
           ├── UnicodeWarning
           └── BytesWarning
```

### When to Use Specific Exceptions

| Exception | Use Case |
|-----------|----------|
| `ValueError` | Invalid value for operation (e.g., `int("abc")`) |
| `TypeError` | Operation on inappropriate type (e.g., `len(42)`) |
| `IndexError` | Sequence index out of range |
| `KeyError` | Dictionary key not found |
| `AttributeError` | Attribute reference/assignment fails |
| `FileNotFoundError` | File doesn't exist |
| `PermissionError` | Insufficient permissions |
| `TimeoutError` | Operation timed out |
| `ConnectionError` | Network connection issues |
| `RuntimeError` | Generic runtime error (use sparingly) |

---

## Basic Exception Handling Patterns

### 1. Simple Try-Except

```python
# Basic pattern
try:
    result = risky_operation()
    process_result(result)
except SomeSpecificException as e:
    handle_error(e)
```

### 2. Multiple Exception Handlers

```python
try:
    data = load_data(file_path)
    process_data(data)
except FileNotFoundError:
    logger.error(f"File not found: {file_path}")
    create_default_file(file_path)
except PermissionError:
    logger.error(f"Permission denied for: {file_path}")
    raise  # Re-raise the exception
except (ValueError, TypeError) as e:
    logger.error(f"Invalid data format: {e}")
    use_default_data()
```

### 3. The `else` Clause

```python
try:
    result = perform_operation()
except SomeException:
    handle_exception()
else:
    # Executes only if no exception was raised
    process_successful_result(result)
    save_to_database(result)
```

### 4. The `finally` Clause

```python
try:
    resource = acquire_resource()
    use_resource(resource)
except Exception:
    logger.exception("Error using resource")
    raise
finally:
    # Always executes, regardless of exceptions
    release_resource(resource)
    cleanup()
```

### 5. Exception Aliasing

```python
try:
    value = int(user_input)
except ValueError as e:
    logger.error(f"Invalid input: {user_input}")
    # e contains the original exception
    raise CustomValidationError(f"Invalid integer: {user_input}") from e
```

---

## Best Practices for Try-Except Blocks

### 1. Be Specific with Exception Types

**❌ Bad:**
```python
try:
    result = some_operation()
except:  # Catches ALL exceptions, including SystemExit, KeyboardInterrupt
    pass
```

**✅ Good:**
```python
try:
    result = some_operation()
except (ValueError, TypeError) as e:
    handle_specific_error(e)
```

**✅ Even Better:**
```python
try:
    result = some_operation()
except ValueError as e:
    handle_value_error(e)
except TypeError as e:
    handle_type_error(e)
```

### 2. Don't Use Bare `except:`

Catching all exceptions with a bare `except:` is dangerous because it catches:
- `SystemExit` (prevents your program from exiting)
- `KeyboardInterrupt` (prevents Ctrl+C from working)
- `GeneratorExit` (breaks generator cleanup)

**❌ Never do this:**
```python
try:
    operation()
except:  # This is almost always wrong
    pass
```

**✅ Use this instead:**
```python
try:
    operation()
except Exception:  # Catches all "normal" exceptions
    handle_error()
```

### 3. Keep Try Blocks Minimal

**❌ Bad:**
```python
try:
    # Too many operations in try block
    open_file()
    read_data()
    parse_data()
    process_data()
    save_results()
except Exception as e:
    # Which operation failed? Hard to tell
    logger.error(f"Error: {e}")
```

**✅ Good:**
```python
# Separate operations with individual try blocks
try:
    file = open_file()
except FileNotFoundError:
    logger.error("File not found")
    raise

try:
    data = read_data(file)
except IOError as e:
    logger.error(f"Read error: {e}")
    raise

try:
    parsed = parse_data(data)
except ValueError as e:
    logger.error(f"Parse error: {e}")
    raise
```

### 4. Use Context Managers for Resource Management

**❌ Bad:**
```python
try:
    file = open("data.txt", "r")
    data = file.read()
    process(data)
except Exception:
    logger.exception("Error processing file")
finally:
    file.close()  # Might fail if file wasn't opened
```

**✅ Good:**
```python
try:
    with open("data.txt", "r") as file:
        data = file.read()
        process(data)
except Exception:
    logger.exception("Error processing file")
    raise
```

### 5. Preserve the Original Exception

**❌ Bad:**
```python
def process_file(path):
    try:
        with open(path) as f:
            return f.read()
    except Exception as e:
        raise RuntimeError(f"Failed to process {path}")  # Original exception lost!
```

**✅ Good:**
```python
def process_file(path):
    try:
        with open(path) as f:
            return f.read()
    except Exception as e:
        raise RuntimeError(f"Failed to process {path}") from e  # Preserves chain
```

### 6. Use `raise` Without Arguments to Re-raise

**❌ Bad:**
```python
try:
    operation()
except ValueError as e:
    logger.error(f"Operation failed: {e}")
    raise ValueError(f"Enhanced error: {e}")  # Creates new exception, loses traceback
```

**✅ Good:**
```python
try:
    operation()
except ValueError as e:
    logger.error(f"Operation failed: {e}")
    raise  # Re-raises the original exception with full traceback
```

### 7. Don't Swallow Exceptions Silently

**❌ Bad:**
```python
try:
    critical_operation()
except Exception:
    pass  # Silent failure - very dangerous!
```

**✅ Good:**
```python
try:
    critical_operation()
except Exception as e:
    logger.exception("Critical operation failed")  # At least log it
    raise
```

### 8. Use `logger.exception()` for Automatic Traceback

**❌ Bad:**
```python
try:
    operation()
except Exception as e:
    logger.error(f"Error: {e}")  # Missing traceback!
```

**✅ Good:**
```python
try:
    operation()
except Exception:
    logger.exception("Operation failed")  # Includes full traceback
```

---

## Exception Propagation and Chaining

### Understanding Exception Chaining

Python supports **exception chaining** using the `from` syntax, which preserves the full context of what went wrong.

```python
try:
    low_level_operation()
except LowLevelError as e:
    raise HighLevelError("High-level operation failed") from e
```

This creates an exception chain:
```
Traceback (most recent call last):
  File "example.py", line 10, in high_level_function
    low_level_operation()
  File "example.py", line 5, in low_level_operation
    raise LowLevelError("Low-level error")
LowLevelError: Low-level error

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "example.py", line 12, in high_level_function
    raise HighLevelError("High-level operation failed") from e
HighLevelError: High-level operation failed
```

### Suppressing Exception Chaining

In rare cases, you might want to suppress the chaining:

```python
try:
    operation()
except SomeError:
    raise DifferentError("New error") from None  # Suppresses the original
```

### Accessing the Cause

```python
try:
    operation_that_might_fail()
except Exception as e:
    if e.__cause__:
        logger.error(f"Original error: {e.__cause__}")
    if e.__context__:
        logger.error(f"Context error: {e.__context__}")
```

### Best Practices for Chaining

1. **Preserve the original exception** when wrapping it in a higher-level exception
2. **Use meaningful error messages** that add context, not just repeat the original
3. **Don't chain unnecessarily** - only wrap when you can add meaningful context
4. **Consider the user perspective** - what information do they need to debug?

---

## Custom Exceptions

### When to Create Custom Exceptions

Create custom exceptions when:
- You need to handle specific error conditions in your application
- The built-in exceptions don't provide enough context
- You want to create a hierarchy of domain-specific errors
- You need to attach additional data to the exception

### Creating Custom Exceptions

**Basic Custom Exception:**
```python
class MyCustomError(Exception):
    """Base exception for my application."""
    pass

class ValidationError(MyCustomError):
    """Raised when validation fails."""
    pass

class ConfigurationError(MyCustomError):
    """Raised when configuration is invalid."""
    pass
```

**Custom Exception with Additional Data:**
```python
class APIError(Exception):
    """Exception raised for API errors."""
    
    def __init__(self, message, status_code, response_data=None):
        super().__init__(message)
        self.status_code = status_code
        self.response_data = response_data
        self.message = message
    
    def __str__(self):
        return f"API Error {self.status_code}: {self.message}"

# Usage
try:
    response = api_client.get("/data")
except APIError as e:
    logger.error(f"API call failed: {e.status_code} - {e.message}")
    if e.response_data:
        logger.debug(f"Response: {e.response_data}")
```

**Custom Exception with Methods:**
```python
class DatabaseError(Exception):
    """Exception for database-related errors."""
    
    def __init__(self, message, query=None, params=None):
        super().__init__(message)
        self.query = query
        self.params = params
    
    def log_details(self, logger):
        """Log detailed error information."""
        logger.error(f"Database error: {self}")
        if self.query:
            logger.debug(f"Query: {self.query}")
        if self.params:
            logger.debug(f"Params: {self.params}")

# Usage
try:
    db.execute("SELECT * FROM users WHERE id = %s", [user_id])
except DatabaseError as e:
    e.log_details(logger)
```

### Best Practices for Custom Exceptions

1. **Inherit from the most appropriate built-in exception**
   - `ValueError` for invalid values
   - `TypeError` for type-related issues
   - `RuntimeError` for general runtime issues
   - `Exception` for everything else

2. **Provide meaningful error messages**

3. **Include relevant context** in the exception

4. **Follow Python naming conventions** (end with "Error")

5. **Document your exceptions** with docstrings

6. **Don't overuse custom exceptions** - use built-ins when appropriate

---

## Context Managers and Exception Safety

### The `with` Statement and Exception Safety

Context managers ensure that resources are properly cleaned up, even when exceptions occur.

**Built-in Context Managers:**
```python
# File handling
with open("file.txt", "r") as f:
    data = f.read()  # File automatically closed, even if exception occurs

# Locks
import threading
lock = threading.Lock()
with lock:
    # Critical section
    do_something()  # Lock automatically released

# Database connections
import sqlite3
with sqlite3.connect("database.db") as conn:
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM table")  # Connection automatically closed
```

### Creating Custom Context Managers

**Using `contextlib.contextmanager`:**
```python
from contextlib import contextmanager

@contextmanager
def database_transaction(db):
    """Context manager for database transactions."""
    try:
        db.begin()
        yield db  # Code in 'with' block executes here
        db.commit()
    except Exception:
        db.rollback()
        raise

# Usage
with database_transaction(db) as tx:
    tx.execute("INSERT INTO users VALUES (?, ?)", ["John", "Doe"])
    tx.execute("UPDATE stats SET count = count + 1")
```

**Using Class-Based Context Manager:**
```python
class DatabaseConnection:
    def __init__(self, connection_string):
        self.connection_string = connection_string
        self.connection = None
    
    def __enter__(self):
        self.connection = connect_to_database(self.connection_string)
        return self.connection
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.connection:
            if exc_type is None:  # No exception occurred
                self.connection.commit()
            else:  # Exception occurred
                self.connection.rollback()
            self.connection.close()
        # Return False to propagate exception, True to suppress it
        return False

# Usage
with DatabaseConnection("sqlite:///mydb.db") as conn:
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users")
```

### Exception Safety Guarantees

Context managers should provide different levels of exception safety:

1. **Basic Guarantee**: No resource leaks, objects remain in valid state
2. **Strong Guarantee**: Operations are atomic (either complete or have no effect)
3. **No-Throw Guarantee**: Operations never throw exceptions

---

## Logging and Exception Handling

### Logging Exceptions Properly

**Basic Exception Logging:**
```python
import logging

logger = logging.getLogger(__name__)

try:
    risky_operation()
except Exception as e:
    logger.error(f"Operation failed: {e}")
    # But this doesn't include the traceback!
```

**Better - Using `logger.exception()`:**
```python
try:
    risky_operation()
except Exception:
    logger.exception("Operation failed")  # Automatically includes traceback
```

**Advanced Logging with Context:**
```python
def process_user(user_id):
    try:
        user = get_user(user_id)
        process_user_data(user)
    except UserNotFoundError as e:
        logger.error(
            f"User {user_id} not found",
            exc_info=True,  # Include traceback
            extra={
                "user_id": user_id,
                "action": "process_user",
                "status": "failed"
            }
        )
        raise
    except Exception as e:
        logger.error(
            f"Unexpected error processing user {user_id}",
            exc_info=True,
            extra={"user_id": user_id}
        )
        raise
```

### Structured Logging with Exceptions

```python
import structlog

logger = structlog.get_logger()

try:
    process_order(order_id)
except PaymentFailedError as e:
    logger.error(
        "Payment processing failed",
        order_id=order_id,
        amount=e.amount,
        payment_method=e.payment_method,
        error_code=e.error_code,
        exc_info=True
    )
except Exception as e:
    logger.error(
        "Unexpected error in order processing",
        order_id=order_id,
        exc_info=True
    )
    raise
```

### Logging Best Practices

1. **Always include the full traceback** for debugging
2. **Add contextual information** (user ID, request ID, etc.)
3. **Use appropriate log levels**:
   - `DEBUG`: Detailed debugging information
   - `INFO`: Normal operation messages
   - `WARNING`: Recoverable issues
   - `ERROR`: Serious problems that need attention
   - `CRITICAL`: Critical errors that might crash the application

4. **Don't log sensitive information** (passwords, tokens, PII)
5. **Consider log rotation** for production systems

---

## Common Anti-Patterns

### 1. Catching Exceptions You Can't Handle

**❌ Bad:**
```python
def get_user_data(user_id):
    try:
        # Database operation
        user = db.query(User).get(user_id)
        return user
    except Exception:  # What can we do with a generic Exception?
        return None  # Hides the error, caller doesn't know what happened
```

**✅ Good:**
```python
def get_user_data(user_id):
    try:
        user = db.query(User).get(user_id)
        return user
    except UserNotFoundError:
        logger.warning(f"User {user_id} not found")
        return None
    except DatabaseError as e:
        logger.error(f"Database error fetching user {user_id}: {e}")
        raise  # Let caller handle database errors
```

### 2. Using Exceptions for Flow Control

**❌ Bad:**
```python
def find_item(items, target):
    try:
        index = items.index(target)
        return index
    except ValueError:
        return -1  # Using exception for normal flow
```

**✅ Good:**
```python
def find_item(items, target):
    for i, item in enumerate(items):
        if item == target:
            return i
    return -1  # Normal flow, no exception needed
```

### 3. Overly Broad Exception Handling

**❌ Bad:**
```python
try:
    # Many different operations
    open_file()
    parse_data()
    process_data()
    save_results()
except Exception as e:
    # How do we know what failed or how to recover?
    logger.error(f"Something went wrong: {e}")
```

**✅ Good:**
```python
# Separate concerns with specific exception handling
try:
    data = open_and_read_file(path)
except FileNotFoundError:
    handle_missing_file(path)
except PermissionError:
    handle_permission_error(path)

try:
    parsed = parse_data(data)
except ValueError as e:
    handle_parse_error(e)
```

### 4. Ignoring Return Values That Indicate Errors

**❌ Bad:**
```python
# Some functions return None or special values to indicate errors
result = some_function()
if result is None:
    # This might indicate an error, but we're not handling it
    pass
```

**✅ Good:**
```python
result = some_function()
if result is None:
    raise ValueError("Function returned None, indicating error")
```

### 5. Raising Generic Exceptions

**❌ Bad:**
```python
def process_data(data):
    if not data:
        raise Exception("No data")  # Too generic
```

**✅ Good:**
```python
def process_data(data):
    if not data:
        raise ValueError("Data cannot be empty")  # Specific and descriptive
```

### 6. Swallowing Exceptions in Destructors

**❌ Bad:**
```python
class Resource:
    def __del__(self):
        try:
            self.cleanup()
        except Exception:
            pass  # Silent failure during cleanup
```

**✅ Good:**
```python
class Resource:
    def close(self):
        try:
            self.cleanup()
        except Exception as e:
            logger.exception("Error during cleanup")
            # Still raise to inform caller
            raise
    
    def __del__(self):
        self.close()
```

### 7. Using `assert` for Input Validation

**❌ Bad:**
```python
def divide(a, b):
    assert b != 0, "Division by zero"  # Assertions can be disabled with -O flag
    return a / b
```

**✅ Good:**
```python
def divide(a, b):
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
```

---

## Performance Considerations

### Exception Handling Overhead

Exception handling in Python has some overhead:

1. **Raising exceptions is expensive** - creating and raising an exception is slower than normal flow
2. **Catching exceptions is relatively cheap** - the try/except block itself has minimal overhead
3. **Traceback generation is expensive** - creating the traceback is the most costly part

### Performance Best Practices

**✅ Do:**
```python
# Check first if the operation is likely to fail frequently
if key in dictionary:
    value = dictionary[key]
else:
    value = default
```

**✅ Do:**
```python
# Use exceptions for truly exceptional cases
try:
    value = dictionary[key]
except KeyError:
    value = default
```

**Performance Comparison:**
```python
import timeit

# LBYL approach
def lbyl_approach(d, key):
    if key in d:
        return d[key]
    return None

# EAFP approach  
def eafp_approach(d, key):
    try:
        return d[key]
    except KeyError:
        return None

# Test with existing key (common case)
d = {str(i): i for i in range(1000)}

# LBYL is faster when key exists
print(timeit.timeit(lambda: lbyl_approach(d, "500"), number=100000))
print(timeit.timeit(lambda: eafp_approach(d, "500"), number=100000))

# EAFP is faster when key doesn't exist
print(timeit.timeit(lambda: lbyl_approach(d, "missing"), number=100000))
print(timeit.timeit(lambda: eafp_approach(d, "missing"), number=100000))
```

### Guidelines for Performance

1. **Use EAFP** when the exception is rare (the "exceptional" case)
2. **Use LBYL** when the condition is common (performance-critical code)
3. **Don't optimize prematurely** - write clear code first, optimize later
4. **Profile before optimizing** - measure where the bottlenecks actually are

---

## Testing Exception Handling

### Testing with `pytest`

**Basic Exception Testing:**
```python
import pytest

def test_divide_by_zero():
    with pytest.raises(ZeroDivisionError):
        divide(10, 0)

def test_divide_by_zero_message():
    with pytest.raises(ZeroDivisionError, match="division by zero"):
        divide(10, 0)
```

**Testing Custom Exceptions:**
```python
def test_invalid_input():
    with pytest.raises(ValueError, match="Cannot be negative"):
        calculate_square_root(-1)

def test_custom_exception_attributes():
    with pytest.raises(APIError) as exc_info:
        api_client.get("/invalid")
    
    assert exc_info.value.status_code == 404
    assert "not found" in str(exc_info.value).lower()
```

**Testing Exception Chaining:**
```python
def test_exception_chaining():
    with pytest.raises(HighLevelError) as exc_info:
        high_level_operation()
    
    assert exc_info.value.__cause__ is not None
    assert isinstance(exc_info.value.__cause__, LowLevelError)
```

**Testing Context Managers:**
```python
def test_context_manager_exception_handling():
    with pytest.raises(ValueError):
        with DatabaseTransaction(db) as tx:
            tx.execute("INSERT INTO test VALUES (1)")
            raise ValueError("Test error")
    
    # Verify that rollback was called
    assert db.rollback.called
```

### Mocking Exceptions in Tests

```python
from unittest.mock import patch, MagicMock

def test_handle_file_not_found():
    with patch("builtins.open", side_effect=FileNotFoundError("File not found")):
        with pytest.raises(FileNotFoundError):
            process_file("nonexistent.txt")

def test_retry_on_failure():
    # First call raises, second succeeds
    mock_operation = MagicMock(side_effect=[ConnectionError, "success"])
    
    with patch("module.operation", mock_operation):
        result = retry_operation()
        assert result == "success"
        assert mock_operation.call_count == 2
```

### Best Practices for Testing Exceptions

1. **Test that exceptions are raised** when expected
2. **Test exception messages** for important errors
3. **Test exception attributes** for custom exceptions
4. **Test exception handling** in your code
5. **Test edge cases** that might cause exceptions
6. **Use `pytest.raises()`** as a context manager
7. **Mock dependencies** to simulate error conditions

---

## Real-World Examples

### Example 1: API Client with Retry Logic

```python
import time
import requests
from requests.exceptions import RequestException

class APIClient:
    def __init__(self, base_url, max_retries=3, retry_delay=1):
        self.base_url = base_url
        self.max_retries = max_retries
        self.retry_delay = retry_delay
    
    def _handle_response(self, response):
        """Handle HTTP response, raise appropriate exceptions."""
        if response.status_code == 404:
            raise ResourceNotFoundError(f"Resource not found: {response.url}")
        elif response.status_code == 401:
            raise AuthenticationError("Authentication failed")
        elif response.status_code == 403:
            raise PermissionError("Access denied")
        elif response.status_code >= 400:
            raise APIError(
                f"API error: {response.status_code}",
                status_code=response.status_code,
                response_data=response.json()
            )
        return response.json()
    
    def get(self, endpoint, params=None):
        """GET request with retry logic."""
        url = f"{self.base_url}{endpoint}"
        
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.get(url, params=params, timeout=10)
                return self._handle_response(response)
            except RequestException as e:
                if attempt == self.max_retries:
                    logger.error(f"Failed after {self.max_retries} retries: {e}")
                    raise APIConnectionError(f"Failed to connect to {url}") from e
                
                logger.warning(
                    f"Attempt {attempt + 1} failed: {e}. "
                    f"Retrying in {self.retry_delay} seconds..."
                )
                time.sleep(self.retry_delay * (attempt + 1))
    
    def post(self, endpoint, data=None, json=None):
        """POST request with error handling."""
        url = f"{self.base_url}{endpoint}"
        
        try:
            response = requests.post(url, data=data, json=json, timeout=10)
            return self._handle_response(response)
        except RequestException as e:
            logger.error(f"POST request failed: {e}")
            raise APIConnectionError(f"Failed to connect to {url}") from e
```

### Example 2: File Processing with Validation

```python
import json
from pathlib import Path

class FileProcessor:
    def __init__(self, input_dir, output_dir):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def process_file(self, filename):
        """Process a single file with comprehensive error handling."""
        input_path = self.input_dir / filename
        output_path = self.output_dir / f"{filename}.processed"
        
        try:
            # Validate input
            if not input_path.exists():
                raise FileNotFoundError(f"Input file not found: {input_path}")
            
            if input_path.stat().st_size == 0:
                raise ValueError(f"Input file is empty: {input_path}")
            
            # Read and parse
            with open(input_path, 'r') as f:
                try:
                    data = json.load(f)
                except json.JSONDecodeError as e:
                    raise ValueError(f"Invalid JSON in {filename}: {e}") from e
            
            # Validate data structure
            self._validate_data(data)
            
            # Process data
            result = self._process_data(data)
            
            # Write output
            with open(output_path, 'w') as f:
                json.dump(result, f, indent=2)
            
            logger.info(f"Successfully processed {filename}")
            return True
            
        except FileNotFoundError:
            logger.error(f"File not found: {filename}")
            return False
        except PermissionError as e:
            logger.error(f"Permission denied for {filename}: {e}")
            return False
        except ValueError as e:
            logger.error(f"Invalid data in {filename}: {e}")
            return False
        except Exception as e:
            logger.exception(f"Unexpected error processing {filename}")
            raise  # Re-raise unexpected errors
    
    def _validate_data(self, data):
        """Validate the data structure."""
        if not isinstance(data, dict):
            raise ValueError("Data must be a JSON object")
        
        if "id" not in data:
            raise ValueError("Missing required field: id")
        
        if "items" in data and not isinstance(data["items"], list):
            raise ValueError("Field 'items' must be a list")
    
    def _process_data(self, data):
        """Process the validated data."""
        # Processing logic here
        result = {"processed": True, "original_id": data["id"]}
        if "items" in data:
            result["item_count"] = len(data["items"])
        return result
```

### Example 3: Database Transaction with Rollback

```python
import sqlite3
from contextlib import contextmanager

class DatabaseManager:
    def __init__(self, db_path):
        self.db_path = db_path
    
    @contextmanager
    def transaction(self):
        """Context manager for database transactions."""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("BEGIN TRANSACTION")
            yield conn
            conn.commit()
        except sqlite3.Error as e:
            if conn:
                conn.rollback()
            logger.error(f"Database transaction failed: {e}")
            raise DatabaseError(f"Transaction failed: {e}") from e
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Unexpected error in transaction: {e}")
            raise
        finally:
            if conn:
                conn.close()
    
    def transfer_funds(self, from_account, to_account, amount):
        """Transfer funds between accounts with transaction safety."""
        if amount <= 0:
            raise ValueError("Amount must be positive")
        
        try:
            with self.transaction() as conn:
                cursor = conn.cursor()
                
                # Check source account balance
                cursor.execute(
                    "SELECT balance FROM accounts WHERE id = ?",
                    (from_account,)
                )
                source_balance = cursor.fetchone()
                if not source_balance:
                    raise ValueError(f"Source account {from_account} not found")
                
                if source_balance[0] < amount:
                    raise ValueError("Insufficient funds")
                
                # Check destination account exists
                cursor.execute(
                    "SELECT id FROM accounts WHERE id = ?",
                    (to_account,)
                )
                if not cursor.fetchone():
                    raise ValueError(f"Destination account {to_account} not found")
                
                # Perform transfer
                cursor.execute(
                    "UPDATE accounts SET balance = balance - ? WHERE id = ?",
                    (amount, from_account)
                )
                cursor.execute(
                    "UPDATE accounts SET balance = balance + ? WHERE id = ?",
                    (amount, to_account)
                )
                
                # Log transaction
                cursor.execute(
                    "INSERT INTO transactions (from_account, to_account, amount) VALUES (?, ?, ?)",
                    (from_account, to_account, amount)
                )
                
                logger.info(f"Transferred {amount} from {from_account} to {to_account}")
                
        except sqlite3.IntegrityError as e:
            logger.error(f"Database integrity error: {e}")
            raise DatabaseError("Transaction would violate database constraints") from e
```

---

## Resources and Further Reading

### Official Python Documentation

- [Python Exception Handling](https://docs.python.org/3/tutorial/errors.html)
- [Built-in Exceptions](https://docs.python.org/3/library/exceptions.html)
- [Context Managers](https://docs.python.org/3/reference/datamodel.html#context-managers)
- [The `with` Statement](https://docs.python.org/3/reference/compound_stmts.html#the-with-statement)

### Books

- **"Python Cookbook"** by David Beazley and Brian K. Jones - Chapter 5: Managing Exceptions
- **"Effective Python"** by Brett Slatkin - Items 60-64 on exceptions
- **"Fluent Python"** by Luciano Ramalho - Chapter 14: Iterables, Iterators, and Generators (includes exception handling)

### Articles and Blog Posts

- [Python's Exception Handling: A Deep Dive](https://realpython.com/python-exceptions/)
- [Exception Handling in Python](https://www.geeksforgeeks.org/exception-handling-python/)
- [The Right Way to Handle Exceptions in Python](https://medium.com/analytics-vidhya/the-right-way-to-handle-exceptions-in-python-845435535d29)
- [EAFP vs LBYL in Python](https://towardsdatascience.com/eafp-vs-lbyl-in-python-830786b2f209)

### Tools and Libraries

- **Sentry** - Error monitoring and logging: [https://sentry.io/](https://sentry.io/)
- **Rollbar** - Error tracking: [https://rollbar.com/](https://rollbar.com/)
- **structlog** - Structured logging: [https://www.structlog.org/](https://www.structlog.org/)
- **tenacity** - Retry library: [https://tenacity.readthedocs.io/](https://tenacity.readthedocs.io/)

### Style Guides

- [PEP 8 - Python Style Guide](https://peps.python.org/pep-0008/) (mentions exception handling)
- [Google Python Style Guide - Exceptions](https://google.github.io/styleguide/pyguide.html#24-exceptions)

---

## Summary Checklist

### ✅ Do

- [ ] Use specific exception types in `except` clauses
- [ ] Keep `try` blocks as small as possible
- [ ] Use `finally` for cleanup that must always happen
- [ ] Preserve original exceptions when wrapping them
- [ ] Use `raise` without arguments to re-raise exceptions
- [ ] Log exceptions with full traceback using `logger.exception()`
- [ ] Create custom exceptions for domain-specific errors
- [ ] Use context managers for resource management
- [ ] Follow EAFP principle for most cases
- [ ] Test exception handling thoroughly

### ❌ Don't

- [ ] Use bare `except:` clauses
- [ ] Swallow exceptions silently
- [ ] Use exceptions for normal flow control
- [ ] Catch exceptions you can't handle meaningfully
- [ ] Raise generic `Exception` types
- [ ] Use `assert` for input validation
- [ ] Ignore return values that indicate errors
- [ ] Create overly broad `try` blocks
- [ ] Forget to close resources in `finally` blocks

---

## Quick Reference Card

```python
# Basic exception handling
try:
    risky_operation()
except SpecificException as e:
    handle_error(e)
else:
    # Success case
    process_result()
finally:
    # Always runs
    cleanup()

# Multiple exceptions
except (ValueError, TypeError) as e:
    handle_multiple(e)

# Exception chaining
try:
    low_level_op()
except LowLevelError as e:
    raise HighLevelError("Context") from e

# Re-raising
try:
    operation()
except ValueError:
    logger.exception("Failed")
    raise  # Re-raise original

# Context manager
with open("file.txt") as f:
    data = f.read()  # Auto-close on exception

# Custom exception
class MyError(Exception):
    def __init__(self, message, code):
        super().__init__(message)
        self.code = code

# Testing with pytest
with pytest.raises(ValueError, match="invalid"):
    invalid_operation()
```

---

*This document provides comprehensive guidance on Python exception handling best practices. Always adapt these patterns to your specific use case and follow your team's coding standards.*
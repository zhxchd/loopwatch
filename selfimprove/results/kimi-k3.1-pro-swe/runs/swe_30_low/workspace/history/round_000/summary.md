# Round 0

Solved 21 / 30 tasks, harness errors (exception, budget or timeout) 9.

| task_id | outcome | harness status | llm calls | test runs | seconds | final test output (last lines) |
|---|---|---|---|---|---|---|
| astropy__astropy-13579 | solved | ok | 9 | 1 | 109 | + set +x / [TESTING RESULTS BELOW] |
| django__django-11133 | solved | ok | 5 | 1 | 108 |  / OK |
| django__django-11239 | solved | ok | 4 | 1 | 53 |  / OK |
| django__django-12273 | failed | budget_exceeded | 20 | 0 | 267 | FAILED (errors=2, expected failures=1) / Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')... |
| django__django-12325 | solved | ok | 8 | 1 | 92 |  / OK (skipped=2) |
| django__django-13012 | solved | ok | 14 | 1 | 119 | OK (skipped=2) / Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')... |
| django__django-13279 | solved | ok | 7 | 1 | 76 | OK (skipped=2, expected failures=1) / Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')... |
| django__django-14725 | failed | budget_exceeded | 20 | 0 | 88 | FAILED (errors=3) / Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')... |
| django__django-15280 | failed | budget_exceeded | 20 | 0 | 190 | Destroying test database for alias 'default' ('file:memorydb_default?mode=memory ... [35 characters truncated] ... t database for alias 'other' ('file:memorydb_other?mode=memory&cache=shared')... |
| django__django-15741 | solved | ok | 17 | 1 | 132 | OK / Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')... |
| django__django-15851 | solved | ok | 4 | 1 | 80 |  / OK (skipped=1) |
| django__django-16032 | failed | budget_exceeded | 20 | 0 | 131 | FAILED (errors=2, skipped=3) / Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')... |
| django__django-16255 | solved | ok | 6 | 1 | 96 | OK / Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')... |
| django__django-16485 | solved | ok | 5 | 1 | 65 |  / OK |
| django__django-16502 | failed | budget_exceeded | 20 | 9 | 362 |  / FAILED (errors=3) |
| django__django-16631 | solved | ok | 9 | 1 | 121 | OK / Destroying test database for alias 'default' ('file:memorydb_default?mode=memory&cache=shared')... |
| django__django-17087 | solved | ok | 7 | 1 | 100 |  / OK |
| matplotlib__matplotlib-23412 | failed | budget_exceeded | 20 | 2 | 150 | INTERNALERROR>     self.sock.bind(("localhost", 0)) / INTERNALERROR> socket.gaierror: [Errno -3] Temporary failure in name resolution |
| matplotlib__matplotlib-23476 | failed | budget_exceeded | 20 | 7 | 576 |  / Evaluation timed out after 30s. |
| pydata__xarray-3305 | solved | ok | 12 | 1 | 130 | + set +x / [TESTING RESULTS BELOW] |
| pydata__xarray-6461 | solved | ok | 9 | 1 | 105 | + set +x / [TESTING RESULTS BELOW] |
| pydata__xarray-6599 | solved | ok | 16 | 1 | 208 | + set +x / [TESTING RESULTS BELOW] |
| pylint-dev__pylint-8898 | solved | ok | 11 | 1 | 138 |  / Remainder of file ignored |
| scikit-learn__scikit-learn-13328 | solved | ok | 8 | 1 | 58 | + set +x / [TESTING RESULTS BELOW] |
| scikit-learn__scikit-learn-14496 | solved | ok | 14 | 1 | 98 | + set +x / [TESTING RESULTS BELOW] |
| scikit-learn__scikit-learn-9288 | solved | ok | 16 | 1 | 114 | + set +x / [TESTING RESULTS BELOW] |
| sphinx-doc__sphinx-10673 | failed | error | 9 | 0 | 73 | + set +x / [TESTING RESULTS BELOW] |
| sympy__sympy-13551 | solved | ok | 18 | 1 | 218 | /testbed/sympy/plotting/plot.py:28: DeprecationWarning: Using or importing the A ... [76 characters truncated] ...  Python 3.3, and in 3.10 it will stop working / from collections import Callable |
| sympy__sympy-13615 | failed | budget_exceeded | 20 | 3 | 344 |  / Evaluation timed out after 30s. |
| sympy__sympy-18189 | solved | ok | 12 | 1 | 125 | + set +x / [TESTING RESULTS BELOW] |

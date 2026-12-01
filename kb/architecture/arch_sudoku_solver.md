---
doc_id: arch_sudoku_solver
title: Backtracking Sudoku Solver with Multi-Solution Detection
category: architecture
tech_stack: [Node.js, JavaScript, Backtracking Algorithms, HTML, CSS, EJS]
timeframe: "2020-2022"
---

## Problem & Algorithmic Requirement
Standard Sudoku solvers stop at the first valid board configuration they encounter, leaving users unable to verify whether an under-constrained puzzle is uniquely solvable or ambiguous. Built a full-stack web application using Node.js, EJS, HTML, and CSS capable of solving arbitrary 9×9 Sudoku grids while classifying solution uniqueness.

## Backtracking Engine & Justification Logic
- **Constraint-Checked Backtracking Search:** Implemented a recursive backtracking solver that prunes invalid digit placements across row, column, and 3×3 sub-grid constraints.
- **Single vs. Multiple Solution Detection:** Extended the search traversal beyond the first valid leaf state to check whether a second distinct solution exists; when a grid admits multiple solutions, the application explicitly returns **two complete valid solutions** to prove non-uniqueness to the user.
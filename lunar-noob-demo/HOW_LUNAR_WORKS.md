# How Lunar Works

Lunar is an AI-powered development harness designed to supercharge your coding workflow. Here's a comprehensive breakdown of how it operates:

## Core Architecture

### 1. **AI Model Integration**
- **Selected Model**: mistral-medium-3-5 (as configured in your setup)
- **Role**: The AI brain that processes your requests, generates code, and provides intelligent responses
- **Capabilities**: Code generation, analysis, debugging, explanation, and automation

### 2. **Tool System**
Lunar provides a set of built-in tools that the AI can use to interact with your development environment:

#### Available Tools:
- **`read`**: Read file contents (replaces cat/sed)
- **`write`**: Create or overwrite files
- **`edit`**: Modify files by replacing specific text
- **`bash`**: Execute bash commands in the current directory

These tools allow the AI to:
- Read and understand your existing codebase
- Create new files and modify existing ones
- Run commands and scripts
- Interact with your development environment

### 3. **Project Management**
- Uses **uv** as the package manager (as specified in AGENTS.md)
- Relies on **pyproject.toml** for project configuration
- Supports Python 3 (python3) as the primary language

## Workflow Process

### Step 1: Request Processing
1. You submit a request or command
2. Lunar's harness receives and parses your input
3. The AI model (mistral-medium-3-5) analyzes your request

### Step 2: Intent Understanding
- The AI determines what you're trying to accomplish
- Identifies if tools are needed to fulfill the request
- Plans the sequence of actions required

### Step 3: Tool Execution
- If tools are needed, Lunar:
  1. Selects the appropriate tool(s)
  2. Constructs the tool call with proper parameters
  3. Executes the tool in your environment
  4. Captures the output (stdout, stderr, exit status)

### Step 4: Response Generation
- The AI processes tool outputs
- Generates a human-readable response
- May include code, explanations, or next steps
- Returns the response to you

### Step 5: Data Logging
- Records the interaction in `~/.lunar/`
- Stores tool calls, performance metrics, and session data
- Maintains history for future reference

## Example Workflow

When you asked to "create hello.py that prints 'welcome to lunar' and run it":

1. **AI Analysis**: Understood you wanted a Python file created and executed
2. **Tool Selection**: Chose the `write` tool to create the file
3. **File Creation**: Used `write` with path "hello.py" and content `print("welcome to lunar")`
4. **Execution**: Used the `bash` tool to run `python3 hello.py`
5. **Output**: Captured "welcome to lunar" and returned it to you
6. **Logging**: Saved the interaction data to `~/.lunar/`

## Key Features

### Context Awareness
- Maintains conversation context across multiple requests
- Remembers previous actions and file states
- Understands project structure and dependencies

### Safety Mechanisms
- **Read-only by default**: Won't modify files without explicit instruction
- **Confirmation prompts**: For potentially destructive actions
- **Error handling**: Graceful handling of tool failures
- **Validation**: Checks file paths and parameters before execution

### Performance Optimization
- **Caching**: Stores frequently accessed data
- **Parallel execution**: Can run multiple tools simultaneously when appropriate
- **Resource management**: Efficient use of system resources

## Configuration

Lunar respects project-specific configurations:

- **AGENTS.md**: Contains project-specific instructions (like "Python is python3" and "Always use uv and pyproject.toml")
- **pyproject.toml**: Project metadata and dependencies
- **.lunar/config**: Potential configuration file for Lunar settings

## Development Environment Integration

### File System Access
- Can read, write, and modify files in your project directory
- Respects .gitignore patterns
- Understands project structure

### Command Execution
- Executes bash commands in the context of your project directory
- Captures both stdout and stderr
- Returns exit codes and execution times

### Language Support
- **Primary**: Python 3 (python3)
- **Project Management**: uv and pyproject.toml
- **Extensible**: Can work with other languages via bash commands

## Data Flow

```
User Request
    ↓
Lunar Harness (Input Processing)
    ↓
AI Model (mistral-medium-3-5)
    ↓
Tool Selection & Planning
    ↓
Tool Execution (read/write/edit/bash)
    ↓
Output Processing
    ↓
Response Generation
    ↓
User Response + Data Logging (to ~/.lunar/)
```

## Best Practices

1. **Be specific**: Clear, detailed requests yield better results
2. **Use incremental steps**: Break complex tasks into smaller requests
3. **Review changes**: Always check file modifications before committing
4. **Leverage context**: Reference previous actions for continuity
5. **Check logs**: Use `~/.lunar/` data for debugging or analysis

## Limitations

- **No internet access**: Cannot fetch external resources unless explicitly configured
- **Sandboxed execution**: Tools run in your environment with your permissions
- **Model limitations**: Bound by the capabilities of mistral-medium-3-5
- **No persistent memory**: Context is maintained per session but not indefinitely

## Advanced Usage

### Chaining Commands
You can chain multiple operations in a single request:
- "Create a Python file, add a function, and test it"
- "Read this file, modify it, and save the changes"

### Project Management
- Initialize new projects with specific tools
- Manage dependencies via uv
- Configure project settings through pyproject.toml

### Debugging
- Check `~/.lunar/` for tool call history
- Review stderr outputs for errors
- Use the `read` tool to inspect files mid-conversation

## Troubleshooting

If something goes wrong:
1. Check the exact error message returned
2. Review the tool call in `~/.lunar/`
3. Verify file paths and permissions
4. Try breaking the request into smaller steps
5. Check if the required tools are available in your environment

## Summary

Lunar works by:
1. Taking your natural language requests
2. Using AI to understand intent
3. Selecting and executing appropriate tools
4. Processing results and providing responses
5. Logging data for future reference

It's designed to be a powerful, safe, and efficient development companion that understands both your requests and your development environment.

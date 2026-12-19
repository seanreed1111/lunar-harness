# Lunar Data Storage

This document explains where Lunar saves data about tool calls, performance metrics, and other operational information.

## Primary Storage Location

**`~/.lunar/`** (in your home directory)

This is the main directory where Lunar stores all global data including:

- **Tool Call History**: Complete logs of all tool invocations, including timestamps, parameters, and results
- **Performance Metrics**: Execution times, resource usage, and performance analytics
- **Session Data**: Information about current and past sessions, including conversation history
- **Cache Files**: Cached data for improved performance and reduced latency
- **Configuration Files**: User preferences and settings

## Project-Specific Storage

**`./.lunar/`** (within each project directory)

Some projects may contain a local `.lunar/` directory that stores:

- Project-specific tool call logs
- Local performance metrics
- Project configuration overrides
- Temporary files generated during tool execution

## Data Types Stored

### Tool Call Data
- Timestamp of each tool call
- Tool name and parameters
- Execution duration
- Return values and outputs
- Error messages and stack traces (if applicable)

### Performance Metrics
- Execution time for each tool call
- Memory usage statistics
- CPU utilization
- Network latency (for remote tools)
- Aggregate performance reports

### Session Information
- Session start and end times
- Number of tool calls per session
- Conversation context
- User interactions

## Accessing the Data

You can explore the data in these directories:

```bash
# View global Lunar data
ls -la ~/.lunar/

# View project-specific Lunar data (if exists)
ls -la ./.lunar/
```

## Data Retention

Lunar typically retains:
- Recent session data for quick access
- Performance metrics for optimization
- Tool call history for debugging and analysis

For specific retention policies, check Lunar's configuration or documentation.

## Privacy Considerations

The data stored by Lunar may include:
- Code snippets from your projects
- File paths and directory structures
- Tool parameters and outputs
- Performance characteristics of your system

Be aware of this when working with sensitive projects or data.

const { execSync } = require('node:child_process');

const ports = [3001, 5173, 5174];
const projectName = 'BikeSharingSystem';

function run(command) {
  try {
    return execSync(command, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return '';
  }
}

const netstat = run(`powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort ${ports.join(',')} -ErrorAction SilentlyContinue | Where-Object { $_.State -eq 'Listen' -and $_.OwningProcess -ne 0 } | Select-Object -ExpandProperty OwningProcess -Unique"`);
const processIds = [...new Set(netstat.split(/\s+/).filter(Boolean))];

for (const processId of processIds) {
  const commandLine = run(`powershell -NoProfile -Command "(Get-CimInstance Win32_Process -Filter 'ProcessId=${processId}' -ErrorAction SilentlyContinue).CommandLine"`);
  if (commandLine.includes(projectName)) {
    run(`powershell -NoProfile -Command "Stop-Process -Id ${processId} -Force"`);
    console.log(`freed port process ${processId}`);
  }
}

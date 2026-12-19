// Local stdio bridge for MCPB clients. Never pass the selected path to a shell.
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const selected = process.env.DASTA_INBOX || '';
if (!path.isAbsolute(selected) || !fs.statSync(selected).isDirectory()) {
  throw new Error('Choose an absolute path to a dedicated invoice directory.');
}
const directory = fs.realpathSync(selected);
if (/[,\x00-\x1f"]/.test(directory) || directory === path.parse(directory).root) {
  throw new Error('Select a dedicated directory without commas, quotes or control characters.');
}
const child = spawn('docker', [
  'run', '--rm', '-i', '--pull=never', '--network=none', '--read-only',
  '--cap-drop=ALL', '--security-opt=no-new-privileges', '--memory=1g', '--pids-limit=128',
  '--tmpfs=/tmp:size=128m,mode=1777,noexec,nosuid',
  '--mount', 'type=bind,source=' + directory + ',target=/inbox,readonly',
  'dasta-erechnung-mcp:0.1.0'
], { stdio: 'inherit', shell: false });
child.on('error', () => { console.error('Docker CLI unavailable.'); process.exitCode = 1; });
for (const signal of ['SIGINT','SIGTERM']) process.on(signal, () => child.kill(signal));
child.on('exit', code => { process.exitCode = code ?? 1; });

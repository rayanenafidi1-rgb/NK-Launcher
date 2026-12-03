const { Client, Authenticator } = require('./silent-client/MinecraftLauncher-core');
const path = require('path');
const fs = require('fs');
const os = require('os');

const username = process.argv[2];
const ram = process.argv[3] || '1G';

if (!username || !/^[A-Za-z0-9_]{3,16}$/.test(username)) {
  console.error('Invalid Minecraft username.');
  process.exit(1);
}

if (!['1G', '1536M', '2G'].includes(ram)) {
  console.error('Invalid memory setting.');
  process.exit(1);
}

const root = path.join(os.homedir(), '.local/share/nfd-launcher');
fs.mkdirSync(root, { recursive: true });

const launcher = new Client();
const options = {
  authorization: Authenticator.getAuth(username),
  root,
  version: { number: '1.21.1', type: 'release', custom: 'fabric-loader-0.20.1-1.21.1' },
  memory: { max: ram, min: '512M' },
  javaPath: 'java',
  timeout: 30000,
  overrides: { maxSockets: 8 }
};

launcher.on('debug', msg => console.log('[DEBUG]', msg));
launcher.on('data', msg => console.log(String(msg)));
launcher.on('close', code => console.log('[GAME CLOSED]', code));

console.log('NK Launcher: Preparing Minecraft 1.21.1...');
console.log('Game folder:', root);
console.log('Offline profile:', username);
console.log('Memory:', ram);

Promise.resolve(launcher.launch(options)).catch(err => {
  console.error('LAUNCH ERROR:', err.stack || err);
  process.exitCode = 1;
});

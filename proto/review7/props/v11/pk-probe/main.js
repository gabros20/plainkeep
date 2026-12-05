// Test-only plugin for the isolated harness: require('obsidian') only resolves inside plugins.
const obsidian = require('obsidian');
module.exports = class PkProbe extends obsidian.Plugin {
  onload() { window.pkObsidian = obsidian; }
};

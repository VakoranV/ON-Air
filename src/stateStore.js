const fs = require("fs");
const path = require("path");

function ensureParent(filePath) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
}

function loadState(filePath) {
  ensureParent(filePath);

  if (!fs.existsSync(filePath)) {
    return { streams: {} };
  }

  const state = JSON.parse(fs.readFileSync(filePath, "utf8"));

  return {
    streams: state.streams && typeof state.streams === "object" ? state.streams : {}
  };
}

function saveState(filePath, state) {
  ensureParent(filePath);
  fs.writeFileSync(filePath, `${JSON.stringify(state, null, 2)}\n`, "utf8");
}

module.exports = {
  loadState,
  saveState
};

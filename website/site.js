const pets = {
  khewvew: { name: "KhewVew", idle: 4, happy: 4, curious: 3, sleeping: 3 },
  momo: { name: "Momo", idle: 4, happy: 4, curious: 4, sleeping: 3 },
  bobo: { name: "Bobo", idle: 4, happy: 4, curious: 4, sleeping: 4 },
  piku: { name: "Piku", idle: 4, happy: 4, curious: 4, sleeping: 4 },
};

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const spriteTimers = new WeakMap();
const moodNames = { idle: "idle", happy: "happy", curious: "curious", sleeping: "sleepy" };
const framePath = (petId, mood, frame) =>
  `assets/pets/${petId}/${petId}-${mood}-${String(frame).padStart(2, "0")}.png`;

let selectedPetId = "khewvew";
let selectedMood = "idle";

const heroImage = document.querySelector("[data-hero-pet]");
const tourImage = document.querySelector("[data-tour-pet]");
const speechBubble = document.querySelector("[data-speech]");
const tourStatus = document.querySelector("[data-tour-status]");
const petSelectionStatus = document.querySelector("[data-pet-selection]");
const heroScene = document.querySelector(".hero-art");
const moodButtons = [...document.querySelectorAll("[data-mood]")];

function animateSprite(image, petId, mood) {
  const previousTimer = spriteTimers.get(image);
  if (previousTimer) window.clearInterval(previousTimer);

  const frameCount = reducedMotion.matches ? 1 : pets[petId][mood];
  let frame = 0;
  image.src = framePath(petId, mood, frame);
  if (frameCount < 2) return;

  const timer = window.setInterval(() => {
    frame = (frame + 1) % frameCount;
    image.src = framePath(petId, mood, frame);
  }, 360);
  spriteTimers.set(image, timer);
}

function updateSelectedPet(petId) {
  selectedPetId = petId;
  selectedMood = "idle";
  const pet = pets[petId];

  for (const button of document.querySelectorAll("[data-pet]")) {
    const isSelected = button.dataset.pet === petId;
    button.classList.toggle("is-selected", isSelected);
    button.setAttribute("aria-pressed", String(isSelected));
  }
  for (const button of moodButtons) {
    button.setAttribute("aria-pressed", String(button.dataset.mood === "idle"));
  }

  document.querySelector(".hero-pet-button").setAttribute("aria-label", `Say hello to ${pet.name}`);
  heroScene.setAttribute("aria-label", `An animated ${pet.name} floating beside a tiny desktop window`);
  heroScene.dataset.pet = petId;
  speechBubble.textContent = `${pet.name === "KhewVew" ? "khewvew" : `hi, ${pet.name}`}!`;
  petSelectionStatus.textContent = `${pet.name} is coming along for the tour. Choose a mood or say hello.`;
  for (const image of [heroImage, tourImage]) {
    image.alt = `${pet.name}'s idle expression`;
    animateSprite(image, petId, selectedMood);
  }
  for (const image of document.querySelectorAll("[data-card-pet]")) {
    animateSprite(image, image.dataset.cardPet, "idle");
  }
  updateTourStatus();
}

function updateTourStatus() {
  tourStatus.textContent = `Showing ${pets[selectedPetId].name} · ${moodNames[selectedMood]}`;
}

function updateMood(mood) {
  selectedMood = mood;
  for (const button of moodButtons) {
    button.setAttribute("aria-pressed", String(button.dataset.mood === mood));
  }
  for (const image of [heroImage, tourImage]) {
    image.alt = `${pets[selectedPetId].name}'s ${moodNames[mood]} expression`;
    animateSprite(image, selectedPetId, mood);
  }
  updateTourStatus();
}

for (const button of document.querySelectorAll("[data-pet]")) {
  button.addEventListener("click", () => updateSelectedPet(button.dataset.pet));
}

for (const button of moodButtons) {
  button.addEventListener("click", () => updateMood(button.dataset.mood));
}

document.querySelector("[data-pet-hello]").addEventListener("click", () => {
  const isHappy = selectedMood !== "happy";
  updateMood(isHappy ? "happy" : "idle");
  speechBubble.textContent = isHappy ? "khew!" : "hehe!";
});

reducedMotion.addEventListener("change", () => {
  for (const image of document.querySelectorAll("[data-card-pet]")) {
    animateSprite(image, image.dataset.cardPet, "idle");
  }
  for (const image of [heroImage, tourImage]) {
    animateSprite(image, selectedPetId, selectedMood);
  }
});

const menuToggle = document.querySelector(".menu-toggle");
const navigation = document.querySelector("#site-nav");

function closeNavigation() {
  menuToggle.setAttribute("aria-expanded", "false");
  navigation.classList.remove("is-open");
}

menuToggle.addEventListener("click", () => {
  const isExpanded = menuToggle.getAttribute("aria-expanded") === "true";
  menuToggle.setAttribute("aria-expanded", String(!isExpanded));
  navigation.classList.toggle("is-open", !isExpanded);
});

navigation.addEventListener("click", (event) => {
  if (event.target.closest("a")) closeNavigation();
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && menuToggle.getAttribute("aria-expanded") === "true") {
    closeNavigation();
    menuToggle.focus();
  }
});

document.querySelector("[data-year]").textContent = String(new Date().getFullYear());

const releasesUrl = "https://api.github.com/repos/vedikaudgir/khewvew/releases/latest";
const releasePageLinks = document.querySelectorAll("[data-release-page]");
const releaseStatuses = document.querySelectorAll("[data-release-status]");
const windowsLinks = document.querySelectorAll('[data-download-link="windows"]');

function makeMacDownloadLink(architecture, asset, releaseVersion) {
  const status = document.querySelector(`[data-macos-${architecture}]`);
  const link = document.createElement("a");
  link.className = "platform-release-link";
  link.href = asset.browser_download_url;
  link.textContent = `Download ${architecture === "arm64" ? "Apple Silicon" : "Intel"} build · v${releaseVersion}`;
  status.replaceWith(link);
}

async function updateReleaseLinks() {
  try {
    const response = await fetch(releasesUrl, {
      headers: { Accept: "application/vnd.github+json" },
    });
    if (!response.ok) throw new Error(`GitHub Releases returned ${response.status}`);

    const release = await response.json();
    if (release.draft || release.prerelease) {
      for (const status of releaseStatuses) {
        status.textContent = "The latest GitHub release is not a public stable release yet.";
      }
      return;
    }

    const version = release.tag_name.replace(/^v/, "");
    const windowsPattern = new RegExp(`^KhewVew-Setup-${version.replaceAll(".", "\\.")}\\.exe$`);
    const windowsAsset = release.assets.find((asset) => windowsPattern.test(asset.name));
    const macAssets = {
      arm64: release.assets.find((asset) => asset.name === "KhewVew-macos-arm64.zip"),
      x86_64: release.assets.find((asset) => asset.name === "KhewVew-macos-x86_64.zip"),
    };

    for (const link of releasePageLinks) link.href = release.html_url;
    for (const status of releaseStatuses) {
      const windowsAvailability = windowsAsset ? "Windows installer available" : "Windows installer not included";
      const macAvailability = Object.values(macAssets).some(Boolean)
        ? "macOS builds available"
        : "macOS bundles not included";
      status.textContent = `Latest published release: v${version} · ${windowsAvailability}; ${macAvailability}`;
    }

    const windowsVersion = document.querySelector("[data-windows-version]");
    if (windowsAsset) {
      for (const link of windowsLinks) link.href = windowsAsset.browser_download_url;
      windowsVersion.textContent = `Available in release v${version}`;
    } else {
      for (const link of windowsLinks) {
        link.href = release.html_url;
        link.textContent = "No installer in this release · view releases ↗";
      }
      windowsVersion.textContent = `No Windows installer in v${version}`;
    }

    for (const architecture of ["arm64", "x86_64"]) {
      const asset = macAssets[architecture];
      const status = document.querySelector(`[data-macos-${architecture}]`);
      status.textContent = asset ? `Available in v${version}` : `Not in v${version}`;
      if (asset) {
        status.classList.add("is-available");
        makeMacDownloadLink(architecture, asset, version);
      }
    }
  } catch (error) {
    for (const status of releaseStatuses) {
      status.textContent = "Could not check for a newer release. The verified v0.1.0 Windows installer remains available.";
    }
    console.warn("Unable to refresh KhewVew release links.", error);
  }
}

updateSelectedPet(selectedPetId);
updateReleaseLinks();

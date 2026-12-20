const repository = "vedikaudgir/khewvew";
const releaseEndpoint = `https://api.github.com/repos/${repository}/releases/latest`;
const windowsAssetPattern = /^KhewVew-Setup-(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)\.exe$/;
const macAssetPattern = /^KhewVew-macos-(arm64|x86_64)\.zip$/;
const browserPlatform = navigator.userAgentData?.platform || navigator.platform;
const isMacOS = /mac/i.test(browserPlatform);
const isWindows = /win/i.test(browserPlatform);

const downloadButtons = [...document.querySelectorAll("[data-download-button]")];
const releaseStatuses = [...document.querySelectorAll("[data-release-status]")];
const releasePage = document.querySelector("[data-release-page]");

function showReleaseUnavailable(message) {
  for (const button of downloadButtons) {
    button.disabled = true;
    button.textContent = "No release yet";
  }
  for (const status of releaseStatuses) status.textContent = message;
}

async function connectLatestRelease() {
  try {
    const response = await fetch(releaseEndpoint, {
      headers: { Accept: "application/vnd.github+json" },
    });
    if (!response.ok) {
      if (response.status === 404) {
        showReleaseUnavailable("No installer or app bundle has been published yet. Check back after the first GitHub release.");
        return;
      }
      throw new Error(`GitHub Releases returned ${response.status}`);
    }

    const release = await response.json();
    if (release.draft || release.prerelease) {
      showReleaseUnavailable("The latest release is not a public stable release yet.");
      return;
    }

    const installer = release.assets.find((asset) => windowsAssetPattern.test(asset.name));
    const macBundles = release.assets.filter((asset) => macAssetPattern.test(asset.name));
    const version = release.tag_name.replace(/^v/, "");
    let downloadUrl = release.html_url;
    let buttonText = `View platform downloads · v${version}`;
    let statusText = `Latest stable release: v${version} · hosted on GitHub`;

    if (isWindows && installer) {
      downloadUrl = installer.browser_download_url;
      buttonText = `Download for Windows · v${version}`;
    } else if (isMacOS && macBundles.length) {
      buttonText = `Choose a macOS build · v${version}`;
      statusText = `Choose Apple Silicon (arm64) or Intel (x86_64) in GitHub Releases.`;
    } else if ((isWindows && !installer) || (isMacOS && !macBundles.length)) {
      showReleaseUnavailable("A build for this platform is not available in the latest release yet.");
      return;
    }

    for (const button of downloadButtons) {
      button.disabled = false;
      button.textContent = buttonText;
      button.addEventListener("click", () => window.location.assign(downloadUrl));
    }
    for (const status of releaseStatuses) {
      status.textContent = statusText;
    }
    releasePage.href = release.html_url;
  } catch (error) {
    showReleaseUnavailable("Couldn’t check GitHub Releases right now. Downloads appear here after they’re published.");
    console.warn("Unable to load the latest KhewVew release.", error);
  }
}

connectLatestRelease();

const menuToggle = document.querySelector(".menu-toggle");
const navigation = document.querySelector("#site-nav");
menuToggle.addEventListener("click", () => {
  const isExpanded = menuToggle.getAttribute("aria-expanded") === "true";
  menuToggle.setAttribute("aria-expanded", String(!isExpanded));
  navigation.classList.toggle("is-open", !isExpanded);
});
navigation.addEventListener("click", (event) => {
  if (event.target.closest("a")) {
    menuToggle.setAttribute("aria-expanded", "false");
    navigation.classList.remove("is-open");
  }
});

const expressions = {
  idle: { image: "idle.png", label: "idle / just vibing", alt: "KhewVew's idle expression" },
  happy: { image: "happy.png", label: "happy / little bounce", alt: "KhewVew's happy expression" },
  curious: { image: "curious.png", label: "curious / what’s that?", alt: "KhewVew's curious expression" },
  sleeping: { image: "sleeping.png", label: "sleeping / zzz", alt: "KhewVew's sleeping expression" },
};

const galleryImage = document.querySelector("[data-gallery-image]");
const galleryLabel = document.querySelector("[data-gallery-label]");
for (const moodButton of document.querySelectorAll("[data-mood]")) {
  moodButton.addEventListener("click", () => {
    const expression = expressions[moodButton.dataset.mood];
    galleryImage.classList.add("is-changing");
    window.setTimeout(() => {
      galleryImage.src = `assets/${expression.image}`;
      galleryImage.alt = expression.alt;
      galleryLabel.textContent = expression.label;
      galleryImage.classList.remove("is-changing");
    }, 110);
    for (const button of document.querySelectorAll("[data-mood]")) {
      button.setAttribute("aria-pressed", String(button === moodButton));
    }
  });
}

const heroPet = document.querySelector("[data-pet-image]");
const speechBubble = document.querySelector("[data-speech]");
const petButton = document.querySelector(".pet-button");
const greetings = ["khew!", "vew!", "khewkhew!", "khewvew!", "khewww!"];
let greetingIndex = 0;
petButton.addEventListener("click", () => {
  greetingIndex = (greetingIndex + 1) % greetings.length;
  const isHappy = heroPet.src.endsWith("/happy.png");
  heroPet.src = isHappy ? "assets/idle.png" : "assets/happy.png";
  speechBubble.textContent = greetings[greetingIndex];
});

document.querySelector("[data-year]").textContent = String(new Date().getFullYear());

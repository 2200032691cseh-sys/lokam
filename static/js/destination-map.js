"use strict";

const controls = document.querySelector("[data-destination-map]");
const locations = [...document.querySelectorAll("[data-place-name]")];

if (controls && locations.length && window.L) {
    const open = controls.querySelector("[data-show-map]");
    const canvas = controls.querySelector("[data-map-canvas]");
    const tiles = controls.querySelector("[data-show-tiles]");
    const status = controls.querySelector("[data-map-status]");
    open.hidden = false;
    open.addEventListener("click", () => {
        canvas.hidden = false;
        const map = L.map(canvas, { scrollWheelZoom: false });
        const markers = locations.map(({ dataset }) => {
            const name = document.createElement("span");
            name.textContent = dataset.placeName;
            return L.marker([Number(dataset.latitude), Number(dataset.longitude)], {
                title: dataset.placeName,
                alt: dataset.placeName,
            }).bindPopup(name);
        });
        const group = L.featureGroup(markers).addTo(map);
        map.fitBounds(group.getBounds(), { maxZoom: 9, padding: [20, 20] });
        open.hidden = true;
        canvas.focus();
        if (tiles) {
            tiles.hidden = false;
            tiles.addEventListener("click", () => {
                const background = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
                    maxZoom: 19,
                    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
                    referrerPolicy: "strict-origin-when-cross-origin",
                });
                background.on("tileerror", () => {
                    status.textContent = "The map background is unavailable. The destination list is still available.";
                });
                background.addTo(map);
                tiles.hidden = true;
                canvas.focus();
            }, { once: true });
        }
    }, { once: true });
}

"use strict";

const searchForm = document.querySelector("[data-global-search]");

if (searchForm) {
    const query = searchForm.elements.namedItem("query");
    const suggestions = document.getElementById("search-suggestions");
    let timer;
    let active;

    function update() {
        clearTimeout(timer);
        active?.abort();
        suggestions.replaceChildren();
        if (query.value.trim().length < 2) {
            return;
        }

        timer = setTimeout(async () => {
            active = new AbortController();
            const request = active;
            const params = new URLSearchParams(new FormData(searchForm));
            try {
                const response = await fetch(searchForm.dataset.suggestUrl + "?" + params, {
                    signal: request.signal,
                });
                if (!response.ok) {
                    return;
                }
                const data = await response.json();
                if (!request.signal.aborted) {
                    suggestions.replaceChildren(...data.suggestions.map((label) => new Option(label, label)));
                }
            } catch {
                if (!request.signal.aborted) {
                    suggestions.replaceChildren();
                }
            }
        }, 250);
    }

    searchForm.addEventListener("input", update);
    searchForm.addEventListener("change", update);
}

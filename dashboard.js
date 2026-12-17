document.addEventListener("DOMContentLoaded", () => {
    const search = document.getElementById("document-search");
    const table = document.getElementById("documents-table");

    if (search && table) {
        search.addEventListener("input", () => {
            const query = search.value.toLowerCase();

            table.querySelectorAll("tbody tr").forEach((row) => {
                row.hidden = !row.textContent.toLowerCase().includes(query);
            });
        });
    }

    // The statistics are supplied by the server in the page itself.
    // These simple charts can be connected to richer analytics later.
});
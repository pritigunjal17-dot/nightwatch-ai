

let responseChart = null;

function updateResponseChart(records) {

    const canvas = document.getElementById("responseChart");

    if (!canvas || typeof Chart === "undefined") {
        return;
    }

    // Select the latest 10 checks that have response times
    const chartRecords = records
        .filter(record => record.response_time !== null)
        .slice(0, 10)
        .reverse();

    const labels = chartRecords.map(record => {
        return record.checked_at.split(" ")[1] || record.checked_at;
    });

    const responseTimes = chartRecords.map(
        record => record.response_time
    );

    if (responseChart) {
        responseChart.destroy();
    }

    responseChart = new Chart(canvas, {
        type: "line",

        data: {
            labels: labels,

            datasets: [{
                label: "Response Time",
                data: responseTimes,

                borderColor: "#a78bfa",
                backgroundColor: "rgba(167, 139, 250, 0.12)",

                borderWidth: 3,
                fill: true,
                tension: 0.4,

                pointRadius: 4,
                pointHoverRadius: 7,
                pointBackgroundColor: "#a78bfa",
                pointBorderColor: "#15151f",
                pointBorderWidth: 2
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    display: false
                },

                tooltip: {
                    backgroundColor: "#20202d",
                    titleColor: "#ffffff",
                    bodyColor: "#c4b5fd",
                    padding: 12,

                    callbacks: {
                        label: function (context) {
                            return " " + context.parsed.y + " seconds";
                        }
                    }
                }
            },

            scales: {
                x: {
                    grid: {
                        display: false
                    },

                    ticks: {
                        color: "#9292a6",
                        font: {
                            size: 10
                        }
                    }
                },

                y: {
                    beginAtZero: true,

                    grid: {
                        color: "rgba(146, 146, 166, 0.12)"
                    },

                    ticks: {
                        color: "#9292a6",
                        font: {
                            size: 10
                        },

                        callback: function (value) {
                            return value + "s";
                        }
                    },

                    title: {
                        display: true,
                        text: "Seconds",
                        color: "#9292a6"
                    }
                }
            }
        }
    });
}

async function loadHistory() {
    const historyBody = document.getElementById("historyBody");

    try {
        const response = await fetch("/history");

        if (!response.ok) {
            throw new Error("Unable to load history");
        }

        const records = await response.json();
        updateResponseChart(records);
        historyBody.replaceChildren();

        // Calculate dashboard statistics
        const total = records.length;

        const online = records.filter(
            record => record.status === "Online"
        ).length;

        const offline = records.filter(
            record => record.status === "Offline"
        ).length;

        const responseTimes = records
            .map(record => record.response_time)
            .filter(time => time !== null && time !== undefined);

        const average = responseTimes.length
            ? responseTimes.reduce((sum, time) => sum + time, 0)
            / responseTimes.length
            : 0;

        document.getElementById("totalChecks").textContent = total;
        document.getElementById("onlineChecks").textContent = online;
        document.getElementById("offlineChecks").textContent = offline;

        document.getElementById("averageResponse").textContent =
            average.toFixed(2) + "s";

        // Display monitoring history
        if (records.length === 0) {
            const row = historyBody.insertRow();
            const cell = row.insertCell();

            cell.colSpan = 5;
            cell.className = "empty-state";
            cell.textContent = "No monitoring history available.";

            return;
        }

        records.forEach(record => {
            const row = historyBody.insertRow();

            const values = [
                record.url,
                record.status,
                record.status_code ?? "N/A",
                record.response_time !== null
                    ? record.response_time + " seconds"
                    : "N/A",
                record.checked_at
            ];

            values.forEach((value, index) => {
                const cell = row.insertCell();
                cell.textContent = value;

                if (index === 1) {
                    if (record.status === "Online") {
                        cell.className = "status-online";
                    } else if (record.status === "Offline") {
                        cell.className = "status-offline";
                    } else {
                        cell.className = "status-issue";
                    }
                }
            });
        });

    } catch (error) {
        historyBody.textContent = "Error loading history.";
        console.error(error);
    }
}


async function checkWebsite() {
    const url = document.getElementById("websiteUrl").value.trim();
    const result = document.getElementById("result");
    const button = document.getElementById("checkButton");

    if (!url) {
        result.textContent = "Please enter a website URL.";
        return;
    }

    button.disabled = true;
    result.textContent = "Checking website...";

    try {
        const response = await fetch("/check", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ url: url })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Request failed");
        }

        result.textContent =
            `Website: ${data.url} | Status: ${data.status} | ` +
            `HTTP Code: ${data.status_code ?? "N/A"} | ` +
            `Response Time: ${data.response_time ?? "N/A"} seconds`;

        await loadHistory();

    } catch (error) {
        result.textContent = "Error: " + error.message;

    } finally {
        button.disabled = false;
    }
}


// Button events
document.getElementById("checkButton")
    .addEventListener("click", checkWebsite);

document.getElementById("refreshButton")
    .addEventListener("click", loadHistory);

// Load saved history when dashboard opens
loadHistory();

// Load registered automatic monitors

async function loadMonitors() {
    const monitorsList = document.getElementById("monitorsList");

    try {
        const response = await fetch("/monitors");

        if (!response.ok) {
            throw new Error("Unable to load monitors");
        }

        const monitors = await response.json();

        monitorsList.replaceChildren();

        if (monitors.length === 0) {
            const message = document.createElement("p");
            message.className = "empty-state";
            message.textContent =
                "No websites registered for automatic monitoring yet.";
            monitorsList.appendChild(message);
            return;
        }

        monitors.forEach(monitor => {
            const item = document.createElement("div");
            item.className = "monitor-item";

            const info = document.createElement("div");
            info.className = "monitor-item-info";

            const website = document.createElement("strong");
            website.textContent = monitor.url;

            const details = document.createElement("small");
            details.textContent =
                `Checking every ${monitor.interval_minutes} minute(s)`;

            const lastCheck = document.createElement("small");
            lastCheck.textContent = monitor.last_checked
                ? `Last checked: ${monitor.last_checked}`
                : "Last checked: Not yet checked";

            const lastStatus = document.createElement("small");

            if (monitor.last_status) {
                lastStatus.textContent =
                    `Last result: ${monitor.last_status}`;

                if (monitor.last_status === "Online") {
                    lastStatus.className = "status-online";
                } else if (monitor.last_status === "Offline") {
                    lastStatus.className = "status-offline";
                } else {
                    lastStatus.className = "status-issue";
                }
            } else {
                lastStatus.textContent = "Last result: Pending";
            }

            info.append(website, details, lastCheck, lastStatus);

            const actions = document.createElement("div");
            actions.className = "monitor-item-actions";

            const status = document.createElement("span");
            status.className = "active-label";
            status.textContent = "● Scheduled";

            const stopButton = document.createElement("button");
            stopButton.className = "stop-monitor-button";
            stopButton.textContent = "Stop";
            stopButton.type = "button";

            stopButton.addEventListener("click", () => {
                stopMonitor(monitor.id);
            });

            actions.append(status, stopButton);
            item.append(info, actions);

            monitorsList.appendChild(item);
        });

    } catch (error) {
        monitorsList.textContent =
            "Error loading registered websites.";
        console.error(error);
    }
}


// Add a website to automatic monitoring
async function addMonitor() {
    const urlInput = document.getElementById("autoWebsiteUrl");
    const intervalInput = document.getElementById("monitorInterval");
    const result = document.getElementById("autoResult");
    const button = document.getElementById("addMonitorButton");

    const url = urlInput.value.trim();
    const interval = Number(intervalInput.value);

    if (!url) {
        result.textContent = "Please enter a website URL.";
        return;
    }

    button.disabled = true;
    result.textContent = "Registering website...";

    try {
        const response = await fetch("/monitors", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ url, interval })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to register website");
        }

        result.textContent =
            `${data.url} is now scheduled for automatic monitoring.`;

        urlInput.value = "";

        await loadMonitors();

    } catch (error) {
        result.textContent = "Error: " + error.message;

    } finally {
        button.disabled = false;
    }
}


// Stop automatic monitoring
async function stopMonitor(id) {
    if (!confirm("Stop automatic monitoring for this website?")) {
        return;
    }

    try {
        const response = await fetch(`/monitors/${id}`, {
            method: "DELETE"
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to stop monitoring");
        }

        document.getElementById("autoResult").textContent =
            "Automatic monitoring stopped.";

        await loadMonitors();

    } catch (error) {
        document.getElementById("autoResult").textContent =
            "Error: " + error.message;
    }
}


// Automatic monitoring button events
document.getElementById("addMonitorButton")
    .addEventListener("click", addMonitor);

document.getElementById("refreshMonitorsButton")
    .addEventListener("click", loadMonitors);

// Load registered monitors when dashboard opens
loadMonitors();

// Automatically refresh dashboard data every 30 seconds
setInterval(() => {
    loadHistory();
    loadMonitors();
}, 30000);
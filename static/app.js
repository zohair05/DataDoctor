document.addEventListener("DOMContentLoaded", () => {
    // 1. Interactive 3D Tilt Cards
    const tiltCards = document.querySelectorAll(".card");
    tiltCards.forEach(card => {
        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            const xc = rect.width / 2;
            const yc = rect.height / 2;
            const dx = (x - xc) / xc;
            const dy = (y - yc) / yc;
            card.style.transform = `rotateY(${dx * 4}deg) rotateX(${-dy * 4}deg) translateY(-2px)`;
        });
        card.addEventListener("mouseleave", () => {
            card.style.transform = "rotateY(0deg) rotateX(0deg) translateY(0px)";
        });
    });

    // 2. Scroll-Triggered Reveals
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add("active");
            }
        });
    }, { threshold: 0.1 });

    document.querySelectorAll(".card, section").forEach(el => {
        el.classList.add("scroll-reveal");
        observer.observe(el);
    });

    // 3. Character Text Reveals for Headings
    document.querySelectorAll("h2, h3").forEach(heading => {
        if (!heading.dataset.animated) {
            heading.dataset.animated = "true";
            const text = heading.innerText;
            heading.innerHTML = text.split("").map((char, i) => 
                char === " " ? " " : `<span class="char-reveal" style="animation-delay: ${i * 0.02}s">${char}</span>`
            ).join("");
        }
    });

    // --- Core Platform Logic ---
    const fileInput = document.getElementById("fileInput");
    const selectedFilesList = document.getElementById("selectedFilesList");
    const uploadBtn = document.getElementById("uploadBtn");
    const statusText = document.getElementById("uploadStatus");
    const resultsSection = document.getElementById("resultsSection");
    const multiComparisonSection = document.getElementById("multiComparisonSection");
    const mainNav = document.getElementById("mainNav");
    const headerTitleContainer = document.getElementById("headerTitleContainer");

    const set = (id, val) => {
        const el = document.getElementById(id);
        if (el) el.innerText = val;
    };

    const navLinks = document.querySelectorAll(".sticky-nav a");
    const pageSections = document.querySelectorAll(".page-section");

    function switchSection(targetId) {
        pageSections.forEach(sec => sec.classList.add("hidden"));
        const targetEl = document.getElementById(targetId);
        if (targetEl) targetEl.classList.remove("hidden");

        navLinks.forEach(link => link.classList.remove("active"));
        const activeLink = document.querySelector(`.sticky-nav a[href="#${targetId}"]`);
        if (activeLink) activeLink.classList.add("active");

        if (multiComparisonSection) {
            if (targetId === "overviewSection" && multiComparisonSection.dataset.hasMultiple === "true") {
                multiComparisonSection.classList.remove("hidden");
            } else {
                multiComparisonSection.classList.add("hidden");
            }
        }
    }

    navLinks.forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            const targetId = link.getAttribute("href").substring(1);
            switchSection(targetId);
            window.scrollTo({ top: 0, behavior: 'smooth' });
        });
    });

    const tabBtns = document.querySelectorAll(".eda-tab-btn");
    tabBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            tabBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            
            const targetId = btn.getAttribute("data-target");
            document.querySelectorAll(".eda-tab-content").forEach(content => {
                content.classList.remove("active");
            });
            const targetEl = document.getElementById(targetId);
            if (targetEl) targetEl.classList.add("active");
        });
    });

    fileInput.addEventListener("change", () => {
        selectedFilesList.innerHTML = "";
        const files = fileInput.files;
        if (files.length > 0) {
            let fileNames = "<strong>📄 Selected Files:</strong><br>";
            for (let i = 0; i < files.length; i++) {
                fileNames += `• ${files[i].name} <br>`;
            }
            selectedFilesList.innerHTML = fileNames;
        }
    });

    uploadBtn.addEventListener("click", async () => {
        const files = fileInput.files;
        if (files.length === 0) {
            alert("Please select at least one dataset.");
            return;
        }

        uploadBtn.disabled = true;
        uploadBtn.innerText = "Uploading dataset(s) ...";
        statusText.innerText = "Processing files securely on local server...";
        resultsSection.classList.add("hidden");
        if (multiComparisonSection) {
            multiComparisonSection.classList.add("hidden");
            delete multiComparisonSection.dataset.hasMultiple;
        }

        const formData = new FormData();
        for (let i = 0; i < files.length; i++) {
            formData.append("files", files[i]);
        }

        try {
            const resUpload = await fetch("/api/upload", { method: "POST", body: formData });
            const dataUpload = await resUpload.json();

            if (!resUpload.ok) throw new Error(dataUpload.detail || "Upload failed");

            if (dataUpload.datasets.length === 1) {
                statusText.innerText = "🔄 Profiling dataset and evaluating data quality...";
                const resAnalyze = await fetch(`/api/analyze/${dataUpload.datasets[0].dataset_id}`);
                const dataAnalyze = await resAnalyze.json();
                
                if (!resAnalyze.ok) throw new Error(dataAnalyze.detail || "Analysis failed");
                
                displayResults(dataAnalyze);
                statusText.innerText = "✓ Analysis complete. Your dataset insights are ready.";
            } else {
                statusText.innerText = "📊 Benchmarking uploaded datasets...";
                const datasetIds = dataUpload.datasets.map(d => d.dataset_id);
                
                const resCompare = await fetch("/api/compare", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ dataset_ids: datasetIds })
                });
                const dataCompare = await resCompare.json();
                
                if (!resCompare.ok) throw new Error(dataCompare.detail || "Comparison failed");
                
                multiComparisonSection.dataset.hasMultiple = "true";
                multiComparisonSection.classList.remove("hidden");
                drawComparisonMatrix(dataCompare.comparison);
                drawMultiDatasetGraph(dataCompare.comparison);
                
                const banner = document.getElementById("recommendationBanner");
                if (banner) {
                    banner.innerText = `RECOMMENDED DATASET: ${dataCompare.winner.filename}`;
                }
                displayResults(dataCompare.winner);
                statusText.innerText = "Comparison Complete.";
            }
        } catch (error) {
            console.error("Error:", error);
            statusText.innerHTML = `<span style="color:var(--danger);">${error.message}</span>`;
        } finally {
            uploadBtn.disabled = false;
            uploadBtn.innerText = "Analyze Dataset(s)";
        }
    });

    function drawComparisonMatrix(comparisonData) {
        const table = document.getElementById("comparisonMatrix");
        if (!table) return;
        let html = `<thead><tr>
            <th style="padding: 8px;">Dataset</th>
            <th style="padding: 8px;">Rows</th>
            <th style="padding: 8px;">Columns</th>
            <th style="padding: 8px;">Missing Cells</th>
            <th style="padding: 8px;">Duplicate Rows</th>
            <th style="padding: 8px;">Outliers</th>
            <th style="padding: 8px;">Datatype Inconsistency</th>
            <th style="padding: 8px;">Sparse Columns</th>
            <th style="padding: 8px;">Constant Columns</th>
        </tr></thead><tbody>`;
        
        comparisonData.forEach(d => {
            if (d.error) {
                html += `<tr><td style="padding: 8px; font-weight:600; color:var(--danger);">${d.filename}</td><td colspan="8" style="color:var(--danger);">${d.error}</td></tr>`;
            } else {
                html += `<tr>
                    <td style="padding: 8px; font-weight: 600; color: var(--accent-dark);">${d.filename}</td>
                    <td style="padding: 8px;">${d.rows}</td>
                    <td style="padding: 8px;">${d.cols}</td>
                    <td style="padding: 8px;">${d.missing_cells_metric}</td>
                    <td style="padding: 8px;">${d.duplicate_rows_metric}</td>
                    <td style="padding: 8px;">${d.outliers_metric}</td>
                    <td style="padding: 8px;">${d.datatype_metric}</td>
                    <td style="padding: 8px;">${d.sparsity_metric}</td>
                    <td style="padding: 8px;">${d.constant_metric}</td>
                </tr>`;
            }
        });
        html += `</tbody>`;
        table.innerHTML = html;
    }

    function drawMultiDatasetGraph(comparisonData) {
        const validData = comparisonData.filter(d => !d.error);
        if (validData.length === 0) return;

        const filenames = validData.map(d => d.filename);
        const rows = validData.map(d => d.rows);
        const cols = validData.map(d => d.cols);

        const trace1 = { x: filenames, y: rows, name: 'Rows', type: 'bar', marker: { color: '#B6FF2E' } };
        const trace2 = { x: filenames, y: cols, name: 'Columns', type: 'bar', marker: { color: '#23262F' } };

        const layout = {
            title: { text: 'Dataset Dimensions Comparison', font: { size: 16, color: '#23262F' } },
            barmode: 'group',
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(0,0,0,0)',
            margin: { t: 40, l: 50, b: 50, r: 20 },
            legend: { orientation: "h", y: 1.15 }
        };

        Plotly.newPlot('multiDatasetComparisonGraph', [trace1, trace2], layout, {responsive: true});
    }

    // Robust AI Explanation & Cleaning Text Formatter (Converts inline hyphens into true bullet lists)
    function renderStructuredAiExplanation(rawText) {
        if (!rawText) return "No analysis text available.";
        
        // Split by markdown headings if present
        let sections = rawText.split(/###\s*/);
        let html = "";

        sections.forEach(sec => {
            if (!sec.trim()) return;
            let lines = sec.split("\n");
            let title = lines[0].trim();
            let contentLines = lines.slice(1);
            let fullContent = contentLines.join(" ").trim();

            // If content contains inline hyphens (e.g. "- Item 1 - Item 2"), split them into an HTML list
            if (fullContent.includes(" - ")) {
                let items = fullContent.split(/\s+-\s+/);
                let listHtml = `<h4 style="color: var(--text-heading); margin-top: 1rem; margin-bottom: 0.4rem; font-weight: 700; font-size: 15px;">${title}</h4><ul style="padding-left: 1.2rem; margin-bottom: 0.8rem; font-size: 13px;">`;
                items.forEach((item, idx) => {
                    if (idx === 0 && !fullContent.startsWith(" - ")) {
                        // introductory text before the first hyphen
                        listHtml = `<p style="margin-bottom: 0.4rem; font-size: 13px;">${item}</p>` + listHtml;
                    } else if (item.trim()) {
                        listHtml += `<li style="margin-bottom: 0.3rem;">${item.trim().replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')}</li>`;
                    }
                });
                listHtml += `</ul>`;
                html += listHtml;
            } else {
                html += `<h4 style="color: var(--text-heading); margin-top: 1rem; margin-bottom: 0.3rem; font-weight: 700; font-size: 15px;">${title}</h4><p style="font-size: 13px; margin-bottom: 0.8rem;">${fullContent.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')}</p>`;
            }
        });

        return html || `<div style="font-size:13px; line-height:1.4;">${rawText.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')}</div>`;
    }

    function displayResults(data) {
        resultsSection.classList.remove("hidden");
        if (headerTitleContainer) headerTitleContainer.classList.remove("hidden");
        if (mainNav) mainNav.classList.remove("hidden");
        switchSection("overviewSection");

        const profile = data.profile || {};
        const qa = data.quality_assessment || {};

        set("valRows", (profile.total_rows || 0).toLocaleString());
        set("valCols", (profile.total_columns || 0).toLocaleString());
        set("valNumCols", profile.numeric_column_count || 0);
        set("valCatCols", profile.categorical_column_count || 0);
        set("valMemory", profile.memory_usage_mb || 0);
        set("valDuplicates", (profile.duplicate_rows || 0).toLocaleString());
        set("valMissing", (profile.missing_data?.total_missing_cells || 0).toLocaleString());

        if (profile.data_preview && profile.data_preview.length > 0) {
            const container = document.getElementById("dataPreviewTableContainer");
            const keys = Object.keys(profile.data_preview[0]);
            let pHtml = `<table class="preview-table"><thead><tr style="background:var(--bg-card-alt);">`;
            keys.forEach(k => pHtml += `<th>${k}</th>`);
            pHtml += `</tr></thead><tbody>`;
            profile.data_preview.forEach(row => {
                pHtml += `<tr>`;
                keys.forEach(k => pHtml += `<td>${row[k] ?? ''}</td>`);
                pHtml += `</tr>`;
            });
            pHtml += `</tbody></table>`;
            container.innerHTML = pHtml;
        }

        const matrixTable = document.getElementById("qualityMatrixTable");
        let isCompletelyGood = true;
        if (matrixTable && qa.quality_matrix) {
            let mHtml = `<thead><tr><th style="padding: 10px;">Dimension</th><th style="padding: 10px;">Measured Value</th><th style="padding: 10px;">Status</th></tr></thead><tbody>`;
            qa.quality_matrix.forEach(row => {
                let badgeClass = "badge-good";
                const st = (row.status || "").toLowerCase();
                if (st === "excellent") badgeClass = "badge-excellent";
                else if (st === "good") badgeClass = "badge-good";
                else if (st === "moderate") { badgeClass = "badge-moderate"; isCompletelyGood = false; }
                else if (st === "poor") { badgeClass = "badge-poor"; isCompletelyGood = false; }
                else if (st === "critical") { badgeClass = "badge-critical"; isCompletelyGood = false; }

                mHtml += `<tr style="border-bottom: 1px solid var(--border-light);">
                    <td style="padding: 10px; font-weight: 600; color: var(--text-heading);">${row.dimension}</td>
                    <td style="padding: 10px;">${row.measured_value}</td>
                    <td style="padding: 10px;"><span class="badge ${badgeClass}">${row.status}</span></td>
                </tr>`;
            });
            mHtml += `</tbody>`;
            matrixTable.innerHTML = mHtml;
        }

        const modelIntegrityContainer = document.getElementById("modelIntegrityContainer");
        if (modelIntegrityContainer) {
            if (profile.class_imbalance && profile.class_imbalance.length > 0) {
                let iHtml = `<strong style="color:var(--status-poor);">⚠ Class imbalance detected</strong><table style="margin-top:0.3rem; font-size:12px;"><thead><tr><th>Column</th><th>Classes</th><th>Dominant Class</th><th>Dominant %</th></tr></thead><tbody>`;
                profile.class_imbalance.forEach(imb => {
                    iHtml += `<tr><td>${imb.column}</td><td>${imb.classes}</td><td>${imb.dominant_class}</td><td>${imb.frequency}%</td></tr>`;
                });
                iHtml += `</tbody></table>`;
                modelIntegrityContainer.innerHTML = iHtml;
            } else {
                modelIntegrityContainer.innerHTML = `<strong style="color:var(--status-excellent);">✓ No severe class imbalance detected.</strong>`;
            }
        }

        if (qa.task_readiness) {
            if (qa.task_readiness.Classification) {
                set("valClassScore", qa.task_readiness.Classification.percentage);
                const el = document.getElementById("classChecklist");
                if (el) el.innerHTML = qa.task_readiness.Classification.checklist.map(c => `<li>${c}</li>`).join('');
            }
            if (qa.task_readiness.Regression) {
                set("valRegScore", qa.task_readiness.Regression.percentage);
                const el = document.getElementById("regChecklist");
                if (el) el.innerHTML = qa.task_readiness.Regression.checklist.map(c => `<li>${c}</li>`).join('');
            }
            if (qa.task_readiness.Clustering) {
                set("valClustScore", qa.task_readiness.Clustering.percentage);
                const el = document.getElementById("clustChecklist");
                if (el) el.innerHTML = qa.task_readiness.Clustering.checklist.map(c => `<li>${c}</li>`).join('');
            }
        }

        const piiContainer = document.getElementById("piiResults");
        if (piiContainer) {
            if (profile.pii_columns && profile.pii_columns.length > 0) {
                piiContainer.innerHTML = `<span style="color:var(--status-critical); font-weight:600;">⚠ Potential Personal Information Detected</span><table style="margin-top:0.5rem; font-size:12px;"><thead><tr><th>Column</th><th>Type</th><th>Matches</th></tr></thead><tbody>` +
                    profile.pii_columns.map(p => `<tr><td>${p.column}</td><td>${p.type}</td><td>${p.matched_count} (${p.match_percentage}%)</td></tr>`).join('') +
                    `</tbody></table>`;
            } else {
                piiContainer.innerHTML = `<span style="color:var(--status-excellent); font-weight:600;">✓ No likely personal-information patterns detected.</span>`;
            }
        }

        const memoryList = document.getElementById("colRiskList");
        if (memoryList && profile.memory_advisor) {
            memoryList.innerHTML = `<p style="margin-bottom:0.3rem;"><strong>Current Memory:</strong> ${profile.memory_advisor.current_memory} MB</p>` +
                                   `<p style="margin-bottom:0.3rem;"><strong>Optimizable Numeric Columns:</strong> ${profile.memory_advisor.optimizable_columns}</p>` +
                                   `<p style="margin-bottom:0.3rem;"><strong>Estimated Savings:</strong> ~${profile.memory_advisor.estimated_savings_mb} MB</p>`;
        }

        const targetLeakageContainer = document.getElementById("targetLeakageContainer");
        if (targetLeakageContainer) {
            const leaks = profile.target_leakage || [];
            if (leaks.length > 0) {
                targetLeakageContainer.innerHTML = `<span style="color:var(--status-poor); font-weight:600;">⚠ Potential target leakage detected:</span><table style="margin-top:0.3rem; font-size:12px;"><thead><tr><th>Column</th><th>Risk</th><th>Reason</th></tr></thead><tbody>` +
                    leaks.map(l => `<tr><td>${l.column}</td><td style="color:var(--status-poor); font-weight:bold;">${l.risk}</td><td>${l.reason}</td></tr>`).join('') + `</tbody></table>`;
            } else {
                targetLeakageContainer.innerHTML = `<span style="color:var(--status-excellent); font-weight:600;">✓ No obvious target leakage patterns detected.</span>`;
            }
        }

        const featureRedundancyContainer = document.getElementById("featureRedundancyContainer");
        if (featureRedundancyContainer) {
            const highCorr = data.correlations?.highly_correlated_pairs || [];
            if (highCorr.length > 0) {
                featureRedundancyContainer.innerHTML = `<span style="color:var(--status-poor); font-weight:600;">⚠ High feature redundancy detected:</span><table style="margin-top:0.3rem; font-size:12px;"><thead><tr><th>Feature Pair</th><th>Correlation</th></tr></thead><tbody>` +
                    highCorr.map(p => `<tr><td>${p.feature_1} ↔ ${p.feature_2}</td><td>${p.correlation} (${p.strength})</td></tr>`).join('') + `</tbody></table>`;
            } else {
                featureRedundancyContainer.innerHTML = `<span style="color:var(--status-excellent); font-weight:600;">✓ No strong feature redundancy detected.</span>`;
            }
        }

        if (profile.descriptive_stats) {
            const descTable = document.getElementById("descStatsTable");
            let dHtml = `<thead><tr><th style="padding: 6px;">Column</th><th>Count</th><th>Mean</th><th>Std</th><th>Min</th><th>25%</th><th>Median</th><th>75%</th><th>Max</th></tr></thead><tbody>`;
            for (const [col, stats] of Object.entries(profile.descriptive_stats)) {
                dHtml += `<tr>
                    <td style="padding: 6px; font-weight:600;">${col}</td>
                    <td>${stats.count ?? 0}</td>
                    <td>${stats.mean ?? 0}</td>
                    <td>${stats.std ?? 0}</td>
                    <td>${stats.min ?? 0}</td>
                    <td>${stats["25%"] ?? 0}</td>
                    <td>${stats["50%"] ?? 0}</td>
                    <td>${stats["75%"] ?? 0}</td>
                    <td>${stats.max ?? 0}</td>
                </tr>`;
            }
            dHtml += `</tbody>`;
            descTable.innerHTML = dHtml;
        }

        if (profile.categorical_stats) {
            const catTable = document.getElementById("catStatsTable");
            let cHtml = `<thead><tr><th style="padding: 6px;">Column</th><th>Unique Categories</th><th>Most Frequent Value</th><th>Frequency</th></tr></thead><tbody>`;
            for (const [col, stats] of Object.entries(profile.categorical_stats)) {
                cHtml += `<tr>
                    <td style="padding: 6px; font-weight:600;">${col}</td>
                    <td>${stats.unique_values ?? 0}</td>
                    <td>${stats.most_frequent ?? ''}</td>
                    <td>${stats.frequency ?? 0}</td>
                </tr>`;
            }
            cHtml += `</tbody>`;
            catTable.innerHTML = cHtml;
        }

        const cardDetails = document.getElementById("cardinalityDetails");
        if (cardDetails && profile.column_cardinality) {
            let cHtml = `<table style="font-size:12px; width:100%;"><thead><tr><th>Column</th><th>Unique Values</th><th>Cardinality</th></tr></thead><tbody>`;
            for (const [col, info] of Object.entries(profile.column_cardinality)) {
                cHtml += `<tr><td>${col}</td><td>${info.unique_values.toLocaleString()}</td><td>${(info.cardinality_ratio * 100).toFixed(2)}%</td></tr>`;
            }
            cHtml += `</tbody></table>`;
            cardDetails.innerHTML = cHtml;
        }

        const dtContainer = document.getElementById("dateTimeAnalysisContainer");
        if (dtContainer) {
            const dtCols = profile.datetime_columns || [];
            if (dtCols.length > 0) {
                let dHtml = `<table style="font-size:12px; width:100%;"><thead><tr><th>Column</th><th>Type</th><th>Valid Values</th><th>Missing</th><th>Min</th><th>Max</th></tr></thead><tbody>`;
                dtCols.forEach(dt => {
                    dHtml += `<tr><td>${dt.column}</td><td>${dt.type}</td><td>${dt.valid_count.toLocaleString()}</td><td>${dt.missing_count}</td><td>${dt.min}</td><td>${dt.max}</td></tr>`;
                });
                dHtml += `</tbody></table>`;
                dtContainer.innerHTML = dHtml;
            } else {
                dtContainer.innerHTML = `<span style="color:var(--status-excellent); font-weight:600;">✓ No date/time columns detected.</span>`;
            }
        }

        const missingAnalysis = document.getElementById("missingValuesAnalysis");
        const missingChartContainer = document.getElementById("missingValueChartContainer");
        if (missingAnalysis) {
            const missingCols = profile.missing_data?.missing_by_column || {};
            if (Object.keys(missingCols).length > 0) {
                let mHtml = `<table style="font-size:12px; width:100%;"><thead><tr><th>Column</th><th>Missing Cells</th></tr></thead><tbody>`;
                for (const [col, count] of Object.entries(missingCols)) {
                    mHtml += `<tr><td>${col}</td><td style="color:var(--status-poor); font-weight:bold;">${count.toLocaleString()}</td></tr>`;
                }
                mHtml += `</tbody></table>`;
                missingAnalysis.innerHTML = mHtml;

                Plotly.newPlot(missingChartContainer, [{
                    x: Object.keys(missingCols), y: Object.values(missingCols), type: 'bar', marker: { color: '#23262F' }
                }], {
                    title: { text: 'Missing Cells by Column', font: { color: '#23262F' } },
                    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
                    margin: { t: 40, l: 40, b: 40, r: 20 }
                }, {responsive: true});
            } else {
                missingAnalysis.innerHTML = `<span style="color:var(--status-excellent); font-weight:600;">✓ No missing values detected in any column.</span>`;
            }
        }

        set("valOutlierCount", (data.outliers?.outlier_count || 0).toLocaleString());
        set("valOutlierPct", data.outliers?.outlier_percentage || 0.0);

        const outlierColList = document.getElementById("outlierColList");
        const outlierBoxPlotContainer = document.getElementById("outlierBoxPlotContainer");
        if (outlierColList) {
            const oCols = data.outliers?.outlier_columns || {};
            const colDetails = data.outliers?.column_details || {};
            if (Object.keys(oCols).length > 0) {
                let oHtml = `<table style="font-size:12px; width:100%;"><thead><tr><th>Column</th><th>Outlier Count</th></tr></thead><tbody>`;
                for (const [col, cnt] of Object.entries(oCols)) {
                    oHtml += `<tr><td>${col}</td><td style="color:var(--status-poor); font-weight:bold;">${cnt}</td></tr>`;
                }
                oHtml += `</tbody></table>`;
                outlierColList.innerHTML = oHtml;

                const boxTraces = [];
                for (const [col, det] of Object.entries(colDetails)) {
                    if (det.outlier_count > 0) {
                        boxTraces.push({
                            type: 'box', name: col,
                            q1: [det.q1], median: [det.median], q3: [det.q3],
                            lowerfence: [det.lower_bound], upperfence: [det.upper_bound],
                            marker: { color: '#23262F' }
                        });
                    }
                }
                if (boxTraces.length > 0) {
                    Plotly.newPlot(outlierBoxPlotContainer, boxTraces, {
                        title: { text: 'Outlier Fences & IQR Distribution (1.5x IQR)', font: { color: '#23262F' } },
                        paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
                        margin: { t: 40, l: 50, b: 40, r: 20 }
                    }, {responsive: true});
                }
            } else {
                outlierColList.innerHTML = `<span style="color:var(--status-excellent);">✓ No outliers detected in evaluated numeric columns.</span>`;
            }
        }

        const corrList = document.getElementById("correlationItems");
        if (corrList) {
            corrList.innerHTML = "";
            const pairs = data.correlations?.highly_correlated_pairs || [];
            if (pairs.length > 0) {
                pairs.forEach(p => {
                    const div = document.createElement("div");
                    div.style.padding = "0.3rem 0";
                    div.innerHTML = `<strong>${p.feature_1} ↔ ${p.feature_2}</strong>: ${p.correlation} (${p.strength})`;
                    corrList.appendChild(div);
                });
            } else {
                corrList.innerHTML = "No highly correlated pairs detected.";
            }
        }

        const allPairsTable = document.getElementById("allPairsTable");
        if (allPairsTable && data.correlations?.all_pairs) {
            const allP = data.correlations.all_pairs;
            if (allP.length > 0) {
                let aHtml = `<thead><tr><th>Feature Pair</th><th>Correlation</th><th>Strength</th></tr></thead><tbody>`;
                allP.forEach(p => {
                    aHtml += `<tr><td>${p.feature_1} ↔ ${p.feature_2}</td><td>${p.correlation}</td><td>${p.strength}</td></tr>`;
                });
                aHtml += `</tbody>`;
                allPairsTable.innerHTML = aHtml;
            }
        }

        const domainContainer = document.getElementById("domainContainer");
        const targetCandidatesContainer = document.getElementById("targetCandidatesContainer");
        
        if (domainContainer && data.ai_explanation) {
            domainContainer.innerHTML = `<div style="font-size:13px; line-height:1.4;">${renderStructuredAiExplanation(data.ai_explanation)}</div>`;
        }

        if (targetCandidatesContainer && profile.target_candidates) {
            const cands = profile.target_candidates;
            if (cands.length > 0) {
                let tHtml = `<table style="font-size:12px; width:100%;"><thead><tr><th>Potential Target</th><th>Type</th><th>Reasoning</th></tr></thead><tbody>`;
                cands.forEach(c => {
                    tHtml += `<tr><td style="font-weight:bold; color:var(--text-heading);">${c.column}</td><td>${c.type}</td><td>${c.reason}</td></tr>`;
                });
                tHtml += `</tbody></table>`;
                targetCandidatesContainer.innerHTML = tHtml;
            } else {
                targetCandidatesContainer.innerHTML = "✓ No obvious potential targets detected.";
            }
        }

        const cleaningMsg = document.getElementById("cleaningStatusMsg");
        const downloadBtn = document.getElementById("downloadCleanedBtn");
        if (data.cleaning_comparison && data.cleaning_comparison.download_url) {
            cleaningMsg.innerHTML = `<span style="color:var(--status-excellent); font-weight:600;">✓ Cleaning completed. Issues were resolved safely on a separate working copy.</span>`;
            downloadBtn.href = data.cleaning_comparison.download_url;
            downloadBtn.classList.remove("hidden");
        } else {
            cleaningMsg.innerHTML = `<span style="color:var(--status-excellent); font-weight:600;">Dataset is already clean. No cleaned file generated.</span>`;
            downloadBtn.classList.add("hidden");
        }

        const compContainer = document.getElementById("comparisonContainer");
        const cleanReadyMsg = document.getElementById("cleanReadyMessage");
        const impactTextEl = document.getElementById("cleaningImpactText");

        if (isCompletelyGood) {
            cleanReadyMsg.innerText = "👍 Dataset is good and ready to use.";
            cleanReadyMsg.style.display = "block";
        } else {
            cleanReadyMsg.innerText = "";
            cleanReadyMsg.style.display = "none";
        }

        if (data.cleaning_comparison && data.cleaning_comparison.metrics) {
            compContainer.style.display = "block";
            const m = data.cleaning_comparison.metrics;
            const compTable = document.getElementById("origVsCleanedTable");
            compTable.innerHTML = `
                <thead><tr><th style="padding: 8px;">Metric</th><th>Original</th><th>Cleaned</th></tr></thead>
                <tbody>
                    <tr><td style="padding: 8px; font-weight:600;">Rows</td><td>${m.original_rows}</td><td>${m.cleaned_rows}</td></tr>
                    <tr><td style="padding: 8px; font-weight:600;">Columns</td><td>${m.original_cols}</td><td>${m.cleaned_cols}</td></tr>
                    <tr><td style="padding: 8px; font-weight:600;">Missing Cells</td><td style="color:var(--status-poor);">${m.original_missing}</td><td style="color:var(--status-excellent);">${m.cleaned_missing}</td></tr>
                    <tr><td style="padding: 8px; font-weight:600;">Duplicate Rows</td><td style="color:var(--status-poor);">${m.original_duplicates}</td><td style="color:var(--status-excellent);">${m.cleaned_duplicates}</td></tr>
                    <tr><td style="padding: 8px; font-weight:600;">Outlier Values</td><td style="color:var(--status-poor);">${m.original_outliers}</td><td style="color:var(--status-excellent);">${m.cleaned_outliers}</td></tr>
                </tbody>
            `;

            if (impactTextEl) {
                impactTextEl.innerHTML = `
                    <strong>Cleaning Impact</strong><br>
                    • Missing Cells: ${m.original_missing} → ${m.cleaned_missing}<br>
                    • Duplicate Rows: ${m.original_duplicates} → ${m.cleaned_duplicates}<br>
                    • Outlier Values: ${m.original_outliers} → ${m.cleaned_outliers}
                `;
            }

            Plotly.newPlot('beforeAfterChart', [
                { x: ['Missing Cells', 'Duplicates', 'Outliers'], y: [m.original_missing, m.original_duplicates, m.original_outliers], name: 'Original', type: 'bar', marker: { color: '#f97316' } },
                { x: ['Missing Cells', 'Duplicates', 'Outliers'], y: [m.cleaned_missing, m.cleaned_duplicates, m.cleaned_outliers], name: 'Cleaned', type: 'bar', marker: { color: '#16a34a' } }
            ], {
                title: { text: 'Quality Dimensions: Original vs. Cleaned', font: { color: '#23262F' } },
                barmode: 'group',
                paper_bgcolor: 'rgba(0,0,0,0)',
                plot_bgcolor: 'rgba(0,0,0,0)',
                margin: { t: 40, l: 40, b: 40, r: 20 }
            }, {responsive: true});
        } else {
            compContainer.style.display = "none";
        }

        const heatmapContainer = document.getElementById("heatmapContainer");
        if (heatmapContainer) {
            if (data.correlations?.matrix && data.correlations.matrix.columns.length > 1) {
                heatmapContainer.innerHTML = "";
                const matrix = data.correlations.matrix;
                Plotly.newPlot('heatmapContainer', [{
                    z: matrix.values, x: matrix.columns, y: matrix.columns, type: 'heatmap', colorscale: 'Greens', zmin: -1, zmax: 1
                }], {
                    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', margin: { t: 10, l: 60, b: 60, r: 10 }, xaxis: { tickangle: -45 }
                }, {responsive: true});
            } else {
                heatmapContainer.innerHTML = `<div style="color: var(--text-muted); display:flex; height:100%; align-items:center; justify-content:center; font-size:13px; text-align:center;">Correlation heatmap requires at least 2 numeric columns.</div>`;
            }
        }
    }
});
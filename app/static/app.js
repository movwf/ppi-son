document.addEventListener('DOMContentLoaded', () => {
  
  // State
  let selectedFile = null;
  let currentExtraction = null;
  let activeLabels = [
    "person", "organization", "location", "address", 
    "email", "phone number", "national ID number", 
    "ip address", "date of birth", "credit card number"
  ];

  // DOM Elements
  const dropzone = document.getElementById('dropzone');
  const fileInput = document.getElementById('file-input');
  const dropzoneFilename = document.getElementById('dropzone-filename');
  const btnLoadSample = document.getElementById('btn-load-sample');

  const thresholdSlider = document.getElementById('threshold-slider');
  const thresholdVal = document.getElementById('threshold-val');
  const labelChipsContainer = document.getElementById('label-chips');
  const btnExtract = document.getElementById('btn-extract');
  const extractSpinner = document.getElementById('extract-spinner');
  const extractIcon = document.getElementById('extract-icon');

  const mappingCard = document.getElementById('mapping-card');
  const mappingTbody = document.getElementById('mapping-tbody');
  const selectAllCheckbox = document.getElementById('select-all-entities');

  const btnSetSynthetic = document.getElementById('btn-set-synthetic');
  const btnSetTokens = document.getElementById('btn-set-tokens');
  const btnSetRedact = document.getElementById('btn-set-redact');

  const btnObfuscate = document.getElementById('btn-obfuscate');
  const obfuscateSpinner = document.getElementById('obfuscate-spinner');
  const obfuscateIcon = document.getElementById('obfuscate-icon');

  const resultsCard = document.getElementById('results-card');
  const statEntities = document.getElementById('stat-entities');
  const statSwaps = document.getElementById('stat-swaps');
  const statPages = document.getElementById('stat-pages');
  const statCoverage = document.getElementById('stat-coverage');

  const downloadPdfBtn = document.getElementById('download-pdf-btn');
  const downloadTextBtn = document.getElementById('download-text-btn');
  const downloadMapBtn = document.getElementById('download-map-btn');

  const diffOriginal = document.getElementById('diff-original');
  const diffObfuscated = document.getElementById('diff-obfuscated');

  // Check Health & Model info
  fetch('/api/health')
    .then(r => r.json())
    .then(data => {
      if (data.model_loaded) {
        document.getElementById('model-status-text').innerText = `${data.model_name.split('/')[1] || data.model_name}`;
        document.getElementById('device-info').innerText = data.device.toUpperCase();
      }
    })
    .catch(err => console.error('Health check failed', err));

  // Render Label Chips
  function renderLabelChips() {
    labelChipsContainer.innerHTML = '';
    const allLabels = [
      "person", "organization", "location", "address", 
      "email", "phone number", "national ID number", 
      "ip address", "date of birth", "credit card number"
    ];

    allLabels.forEach(lbl => {
      const chip = document.createElement('span');
      chip.className = `chip ${activeLabels.includes(lbl) ? 'active' : ''}`;
      chip.innerText = lbl;
      chip.addEventListener('click', () => {
        if (activeLabels.includes(lbl)) {
          activeLabels = activeLabels.filter(l => l !== lbl);
        } else {
          activeLabels.push(lbl);
        }
        renderLabelChips();
      });
      labelChipsContainer.appendChild(chip);
    });
  }
  renderLabelChips();

  // Threshold slider change
  thresholdSlider.addEventListener('input', (e) => {
    thresholdVal.innerText = parseFloat(e.target.value).toFixed(2);
  });

  // File Upload Handlers
  dropzone.addEventListener('click', () => fileInput.click());
  
  dropzone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropzone.classList.add('drag-active');
  });

  dropzone.addEventListener('dragleave', () => {
    dropzone.classList.remove('drag-active');
  });

  dropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzone.classList.remove('drag-active');
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelected(e.dataTransfer.files[0]);
    }
  });

  fileInput.addEventListener('change', (e) => {
    if (e.target.files && e.target.files[0]) {
      handleFileSelected(e.target.files[0]);
    }
  });

  function handleFileSelected(file) {
    selectedFile = file;
    dropzoneFilename.innerHTML = `<i class="fa-solid fa-file-circle-check" style="color: var(--accent-teal);"></i> ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
  }

  // Load Sample Handler
  btnLoadSample.addEventListener('click', async () => {
    setExtractLoading(true);
    try {
      const res = await fetch('/api/sample');
      if (!res.ok) throw new Error('Failed to load sample data.');
      const data = await res.json();
      currentExtraction = data;
      selectedFile = null;
      dropzoneFilename.innerHTML = `<i class="fa-solid fa-file-circle-check" style="color: var(--accent-teal);"></i> example-data.pdf (Loaded)`;
      renderMappingTable(data.entities);
    } catch (err) {
      alert('Error loading sample: ' + err.message);
    } finally {
      setExtractLoading(false);
    }
  });

  // Extract Sensitive Entities Handler
  btnExtract.addEventListener('click', async () => {
    if (!selectedFile && !currentExtraction) {
      alert('Please upload a PDF document or click "Load Sample Contract" first.');
      return;
    }

    if (selectedFile) {
      setExtractLoading(true);
      const formData = new FormData();
      formData.append('file', selectedFile);
      formData.append('labels', activeLabels.join(','));
      formData.append('threshold', thresholdSlider.value);

      try {
        const res = await fetch('/api/extract', {
          method: 'POST',
          body: formData
        });

        if (!res.ok) {
          const errJson = await res.json();
          throw new Error(errJson.detail || 'Extraction failed');
        }

        const data = await res.json();
        currentExtraction = data;
        renderMappingTable(data.entities);
      } catch (err) {
        alert('Extraction Error: ' + err.message);
      } finally {
        setExtractLoading(false);
      }
    } else if (currentExtraction) {
      // Re-extract using raw text
      setExtractLoading(true);
      const formData = new FormData();
      formData.append('raw_text_input', currentExtraction.raw_text);
      formData.append('labels', activeLabels.join(','));
      formData.append('threshold', thresholdSlider.value);

      try {
        const res = await fetch('/api/extract', {
          method: 'POST',
          body: formData
        });
        const data = await res.json();
        currentExtraction = data;
        renderMappingTable(data.entities);
      } catch (err) {
        alert('Extraction Error: ' + err.message);
      } finally {
        setExtractLoading(false);
      }
    }
  });

  function setExtractLoading(isLoading) {
    if (isLoading) {
      extractSpinner.classList.remove('hidden');
      extractIcon.classList.add('hidden');
      btnExtract.disabled = true;
    } else {
      extractSpinner.classList.add('hidden');
      extractIcon.classList.remove('hidden');
      btnExtract.disabled = false;
    }
  }

  // Render Mapping Table
  function renderMappingTable(entities) {
    mappingTbody.innerHTML = '';
    mappingCard.classList.remove('hidden');
    resultsCard.classList.add('hidden');

    if (!entities || entities.length === 0) {
      mappingTbody.innerHTML = `<tr><td colspan="7" style="text-align: center; padding: 2rem; color: var(--text-muted);">No sensitive entities detected with current threshold. Try lowering the threshold or adjusting categories.</td></tr>`;
      return;
    }

    entities.forEach(ent => {
      const tr = document.createElement('tr');
      tr.id = `row-${ent.id}`;

      // Entity tag style
      let tagClass = 'tag-person';
      if (ent.label.includes('org')) tagClass = 'tag-org';
      else if (ent.label.includes('address') || ent.label.includes('location')) tagClass = 'tag-location';
      else if (ent.label.includes('email')) tagClass = 'tag-email';
      else if (ent.label.includes('phone')) tagClass = 'tag-phone';
      else if (ent.label.includes('id') || ent.label.includes('number')) tagClass = 'tag-id';

      tr.innerHTML = `
        <td><input type="checkbox" class="entity-enable-cb" data-id="${ent.id}" checked></td>
        <td><span class="entity-text">${escapeHtml(ent.text)}</span></td>
        <td><span class="tag-badge ${tagClass}">${ent.label}</span></td>
        <td><span style="font-weight: 600; color: #a5b4fc;">${(ent.score * 100).toFixed(0)}%</span></td>
        <td><span style="color: var(--text-muted);">${ent.count}x</span></td>
        <td>
          <select class="input-select strategy-select" data-id="${ent.id}">
            <option value="synthetic" ${ent.strategy === 'synthetic' ? 'selected' : ''}>Synthetic (Fake)</option>
            <option value="token" ${ent.strategy === 'token' ? 'selected' : ''}>Token ([${ent.label.toUpperCase().replace(/\s+/g, '_')}])</option>
            <option value="redaction" ${ent.strategy === 'redaction' ? 'selected' : ''}>Redacted (████)</option>
            <option value="hash" ${ent.strategy === 'hash' ? 'selected' : ''}>Hashed</option>
          </select>
        </td>
        <td>
          <input type="text" class="input-text replacement-input" data-id="${ent.id}" value="${escapeHtml(ent.replacement)}">
        </td>
      `;

      mappingTbody.appendChild(tr);
    });

    // Handle strategy change
    document.querySelectorAll('.strategy-select').forEach(select => {
      select.addEventListener('change', (e) => {
        const id = e.target.dataset.id;
        const entity = currentExtraction.entities.find(ent => ent.id === id);
        const replacementInput = document.querySelector(`.replacement-input[data-id="${id}"]`);
        
        if (entity) {
          entity.strategy = e.target.value;
          if (e.target.value === 'synthetic') {
            replacementInput.value = entity.replacement;
          } else if (e.target.value === 'token') {
            const tokenTag = entLabelToToken(entity.label);
            replacementInput.value = `[${tokenTag}]`;
          } else if (e.target.value === 'redaction') {
            replacementInput.value = '█'.repeat(Math.min(entity.text.length, 10));
          } else if (e.target.value === 'hash') {
            replacementInput.value = `[HASH-${hashString(entity.text)}]`;
          }
        }
      });
    });
  }

  function entLabelToToken(lbl) {
    if (lbl.includes('person')) return 'PERSON';
    if (lbl.includes('org')) return 'ORG';
    if (lbl.includes('email')) return 'EMAIL';
    if (lbl.includes('phone')) return 'PHONE';
    if (lbl.includes('address') || lbl.includes('location')) return 'ADDRESS';
    if (lbl.includes('id')) return 'NATIONAL_ID';
    return lbl.toUpperCase().replace(/\s+/g, '_');
  }

  function hashString(str) {
    let hash = 0;
    for (let i = 0; i < str.length; i++) {
      hash = ((hash << 5) - hash) + str.charCodeAt(i);
      hash |= 0;
    }
    return Math.abs(hash).toString(16).substring(0, 6);
  }

  // Bulk Actions
  btnSetSynthetic.addEventListener('click', () => setAllStrategies('synthetic'));
  btnSetTokens.addEventListener('click', () => setAllStrategies('token'));
  btnSetRedact.addEventListener('click', () => setAllStrategies('redaction'));

  function setAllStrategies(strategy) {
    document.querySelectorAll('.strategy-select').forEach(select => {
      select.value = strategy;
      select.dispatchEvent(new Event('change'));
    });
  }

  selectAllCheckbox.addEventListener('change', (e) => {
    document.querySelectorAll('.entity-enable-cb').forEach(cb => {
      cb.checked = e.target.checked;
    });
  });

  // Apply Obfuscation & Swap
  btnObfuscate.addEventListener('click', async () => {
    if (!currentExtraction) return;

    setObfuscateLoading(true);

    // Build mapping list from table rows
    const mappings = [];
    currentExtraction.entities.forEach(ent => {
      const cb = document.querySelector(`.entity-enable-cb[data-id="${ent.id}"]`);
      const strategySelect = document.querySelector(`.strategy-select[data-id="${ent.id}"]`);
      const replacementInput = document.querySelector(`.replacement-input[data-id="${ent.id}"]`);

      mappings.push({
        id: ent.id,
        text: ent.text,
        label: ent.label,
        strategy: strategySelect ? strategySelect.value : 'synthetic',
        replacement: replacementInput ? replacementInput.value : ent.replacement,
        enabled: cb ? cb.checked : true
      });
    });

    try {
      const res = await fetch('/api/obfuscate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          document_id: currentExtraction.document_id,
          raw_text: currentExtraction.raw_text,
          mappings: mappings,
          redact_pdf: true
        })
      });

      if (!res.ok) throw new Error('Obfuscation failed.');
      const responseData = await res.json();
      displayResults(responseData, mappings);
    } catch (err) {
      alert('Obfuscation Error: ' + err.message);
    } finally {
      setObfuscateLoading(false);
    }
  });

  function setObfuscateLoading(isLoading) {
    if (isLoading) {
      obfuscateSpinner.classList.remove('hidden');
      obfuscateIcon.classList.add('hidden');
      btnObfuscate.disabled = true;
    } else {
      obfuscateSpinner.classList.add('hidden');
      obfuscateIcon.classList.remove('hidden');
      btnObfuscate.disabled = false;
    }
  }

  // Display Results & Render Diff
  function displayResults(data, mappings) {
    resultsCard.classList.remove('hidden');

    statEntities.innerText = data.entities_count;
    statSwaps.innerText = data.total_replacements;
    statPages.innerText = currentExtraction.total_pages;

    if (data.pdf_available && data.pdf_download_url) {
      downloadPdfBtn.href = data.pdf_download_url;
      downloadPdfBtn.classList.remove('hidden');
    } else {
      downloadPdfBtn.classList.add('hidden');
    }

    if (data.map_download_url) {
      downloadMapBtn.href = data.map_download_url;
    }

    downloadTextBtn.onclick = () => {
      const blob = new Blob([data.obfuscated_text], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `obfuscated_${currentExtraction.document_id.substring(0, 8)}.txt`;
      a.click();
    };

    // Render Side-by-Side Diff with Highlights
    renderDiffViewer(currentExtraction.raw_text, data.obfuscated_text, mappings);

    // Scroll results into view smoothly
    resultsCard.scrollIntoView({ behavior: 'smooth' });
  }

  function renderDiffViewer(rawText, obfuscatedText, mappings) {
    let highlightedOriginal = escapeHtml(rawText);
    let highlightedObfuscated = escapeHtml(obfuscatedText);

    const activeItems = mappings.filter(m => m.enabled && m.text.trim());
    activeItems.sort((a, b) => b.text.length - a.text.length);

    activeItems.forEach(item => {
      const escapedTarget = escapeRegex(escapeHtml(item.text));
      const escapedReplacement = escapeRegex(escapeHtml(item.replacement));

      const origRegex = new RegExp(`(${escapedTarget})`, 'gi');
      highlightedOriginal = highlightedOriginal.replace(origRegex, '<mark class="original">$1</mark>');

      if (item.replacement.trim()) {
        const obfRegex = new RegExp(`(${escapedReplacement})`, 'gi');
        highlightedObfuscated = highlightedObfuscated.replace(obfRegex, '<mark class="obfuscated">$1</mark>');
      }
    });

    diffOriginal.innerHTML = highlightedOriginal;
    diffObfuscated.innerHTML = highlightedObfuscated;
  }

  function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
  }

  function escapeRegex(string) {
    return string.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }

});

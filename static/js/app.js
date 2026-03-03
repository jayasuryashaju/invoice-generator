/**
 * Powerenough Performance - Invoice Generator
 * Dynamic form logic, calculations, and PDF generation via new-tab approach
 */

document.addEventListener('DOMContentLoaded', () => {
    const itemsBody = document.getElementById('itemsBody');
    const addItemBtn = document.getElementById('addItemBtn');
    const generateBtn = document.getElementById('generateBtn');
    const subtotalEl = document.getElementById('subtotal');
    const grandTotalEl = document.getElementById('grandTotal');
    const shippingInput = document.getElementById('shipping');
    const loadingOverlay = document.getElementById('loadingOverlay');
    const invoiceNumInput = document.getElementById('invoice_number');
    const headerInvoiceNum = document.getElementById('headerInvoiceNum');

    let rowCount = 1;

    // ===== Date format helper: YYYY-MM-DD → DD-MM-YYYY =====
    function formatDateForDisplay(isoDate) {
        if (!isoDate) return '';
        const parts = isoDate.split('-');
        if (parts.length === 3) return `${parts[2]}-${parts[1]}-${parts[0]}`;
        return isoDate;
    }

    // ===== Sync invoice number to header badge =====
    invoiceNumInput.addEventListener('input', () => {
        headerInvoiceNum.textContent = invoiceNumInput.value;
    });

    // ===== Sync date to header badge =====
    const dateInput = document.getElementById('invoice_date');
    const headerDate = document.getElementById('headerDate');
    dateInput.addEventListener('change', () => {
        headerDate.textContent = formatDateForDisplay(dateInput.value);
    });

    // ===== Add Item Row =====
    addItemBtn.addEventListener('click', () => {
        rowCount++;
        const tr = document.createElement('tr');
        tr.className = 'item-row';
        tr.dataset.row = rowCount;
        tr.innerHTML = `
            <td class="col-num"><span class="row-number">${rowCount}</span></td>
            <td class="col-desc"><input type="text" class="item-desc" placeholder="Product description"></td>
            <td class="col-qty"><input type="number" class="item-qty" value="1" min="1"></td>
            <td class="col-rate"><input type="number" class="item-rate" value="0" min="0" step="0.01"></td>
            <td class="col-discount"><input type="number" class="item-discount" value="0" min="0" step="0.01"></td>
            <td class="col-total"><span class="item-total">0.00</span></td>
            <td class="col-action">
                <button type="button" class="btn-remove-item" title="Remove">
                    <span class="material-icons-round">delete</span>
                </button>
            </td>
        `;
        itemsBody.appendChild(tr);

        // Animate in
        tr.style.opacity = '0';
        tr.style.transform = 'translateY(-10px)';
        requestAnimationFrame(() => {
            tr.style.transition = 'all 0.3s ease';
            tr.style.opacity = '1';
            tr.style.transform = 'translateY(0)';
        });

        attachRowListeners(tr);
        updateRowNumbers();
    });

    // ===== Remove Item Row =====
    itemsBody.addEventListener('click', (e) => {
        const removeBtn = e.target.closest('.btn-remove-item');
        if (removeBtn) {
            const row = removeBtn.closest('tr');
            if (itemsBody.querySelectorAll('.item-row').length > 1) {
                row.style.transition = 'all 0.25s ease';
                row.style.opacity = '0';
                row.style.transform = 'translateX(20px)';
                setTimeout(() => {
                    row.remove();
                    updateRowNumbers();
                    recalculate();
                }, 250);
            }
        }
    });

    // ===== Attach listeners to a row =====
    function attachRowListeners(row) {
        const inputs = row.querySelectorAll('.item-qty, .item-rate, .item-discount');
        inputs.forEach(input => {
            input.addEventListener('input', () => {
                calculateRowTotal(row);
                recalculate();
            });
        });
    }

    // ===== Calculate single row total =====
    function calculateRowTotal(row) {
        const qty = parseFloat(row.querySelector('.item-qty').value) || 0;
        const rate = parseFloat(row.querySelector('.item-rate').value) || 0;
        const discount = parseFloat(row.querySelector('.item-discount').value) || 0;
        const total = (qty * rate) - discount;
        row.querySelector('.item-total').textContent = formatNumber(total);
        return total;
    }

    // ===== Recalculate totals =====
    function recalculate() {
        const rows = itemsBody.querySelectorAll('.item-row');
        let subtotal = 0;
        rows.forEach(row => {
            subtotal += calculateRowTotal(row);
        });

        const shipping = parseFloat(shippingInput.value) || 0;
        const grandTotal = subtotal + shipping;

        subtotalEl.textContent = formatNumber(subtotal);
        grandTotalEl.textContent = formatNumber(grandTotal);
    }

    // ===== Shipping input listener =====
    shippingInput.addEventListener('input', recalculate);

    // ===== Format number Indian style =====
    function formatNumber(num) {
        return num.toLocaleString('en-IN', {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
    }

    // ===== Update row numbers =====
    function updateRowNumbers() {
        const rows = itemsBody.querySelectorAll('.item-row');
        rows.forEach((row, index) => {
            row.querySelector('.row-number').textContent = index + 1;
            row.dataset.row = index + 1;
        });
        rowCount = rows.length;
    }

    // ===== Generate Invoice PDF =====
    generateBtn.addEventListener('click', async () => {
        const customerName = document.getElementById('customer_name').value;

        // Validate customer name
        if (!customerName.trim()) {
            shakeElement(document.getElementById('customer_name'));
            document.getElementById('customer_name').focus();
            return;
        }

        // Validate item descriptions
        const rows = itemsBody.querySelectorAll('.item-row');
        let hasEmptyDesc = false;
        rows.forEach(row => {
            if (!row.querySelector('.item-desc').value.trim()) {
                hasEmptyDesc = true;
                shakeElement(row.querySelector('.item-desc'));
            }
        });
        if (hasEmptyDesc) return;

        // Show loading
        loadingOverlay.classList.add('active');

        // Collect items
        const items = [];
        rows.forEach(row => {
            const qty = parseFloat(row.querySelector('.item-qty').value) || 0;
            const rate = parseFloat(row.querySelector('.item-rate').value) || 0;
            const discount = parseFloat(row.querySelector('.item-discount').value) || 0;
            items.push({
                description: row.querySelector('.item-desc').value.trim(),
                qty: qty,
                rate: rate,
                discount: discount,
                total: (qty * rate) - discount
            });
        });

        const payload = {
            invoice_number: document.getElementById('invoice_number').value,
            invoice_date: formatDateForDisplay(document.getElementById('invoice_date').value),
            customer_name: customerName,
            customer_address: document.getElementById('customer_address').value,
            customer_phone: document.getElementById('customer_phone').value,
            customer_email: document.getElementById('customer_email').value,
            customer_gst: document.getElementById('customer_gst').value,
            shipping: parseFloat(shippingInput.value) || 0,
            items: items
        };

        try {
            // POST to server, get rendered invoice HTML
            const response = await fetch('/generate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!response.ok) throw new Error('Server error');

            const html = await response.text();

            // Open the invoice in a new tab
            const newTab = window.open('', '_blank');
            newTab.document.write(html);
            newTab.document.close();

        } catch (error) {
            console.error('Error:', error);
            alert('Failed to generate invoice. Please try again.');
        } finally {
            loadingOverlay.classList.remove('active');
        }
    });

    // ===== Shake animation for validation =====
    function shakeElement(el) {
        el.style.borderColor = '#ef4444';
        el.style.animation = 'shake 0.4s ease';
        setTimeout(() => {
            el.style.borderColor = '';
            el.style.animation = '';
        }, 600);
    }

    // Add shake keyframes
    const styleSheet = document.createElement('style');
    styleSheet.textContent = `
        @keyframes shake {
            0%, 100% { transform: translateX(0); }
            20% { transform: translateX(-6px); }
            40% { transform: translateX(6px); }
            60% { transform: translateX(-4px); }
            80% { transform: translateX(4px); }
        }
    `;
    document.head.appendChild(styleSheet);

    // ===== Initialize first row =====
    const firstRow = itemsBody.querySelector('.item-row');
    if (firstRow) {
        attachRowListeners(firstRow);
    }
});

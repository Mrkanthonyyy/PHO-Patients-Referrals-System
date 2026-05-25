(function () {
  'use strict';

  const MODAL_ID = 'signOutConfirmModal';
  const CONFIRM_BTN_ID = 'confirmSignOutBtn';

  function isLogoutLink(anchor) {
    if (!anchor || !anchor.href) return false;
    try {
      const url = new URL(anchor.href, window.location.origin);
      return url.pathname === '/logout' || url.pathname.endsWith('/logout');
    } catch {
      return false;
    }
  }

  function ensureModal() {
    let modalEl = document.getElementById(MODAL_ID);
    if (modalEl) return modalEl;

    modalEl = document.createElement('div');
    modalEl.className = 'modal fade';
    modalEl.id = MODAL_ID;
    modalEl.tabIndex = -1;
    modalEl.setAttribute('aria-labelledby', MODAL_ID + 'Label');
    modalEl.setAttribute('aria-hidden', 'true');

    modalEl.innerHTML = `
      <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content">
          <div class="modal-header bg-danger text-white">
            <h5 class="modal-title" id="${MODAL_ID}Label">Confirm Sign Out</h5>
            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Close"></button>
          </div>
          <div class="modal-body">
            Are you sure you want to sign out?
          </div>
          <div class="modal-footer">
            <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancel</button>
            <button type="button" class="btn btn-danger" id="${CONFIRM_BTN_ID}">Sign Out</button>
          </div>
        </div>
      </div>
    `;

    document.body.appendChild(modalEl);
    return modalEl;
  }

  function init() {
    const dropdownMenus = document.querySelectorAll('.profile-dropdown-menu');
    if (!dropdownMenus.length) return;

    const logoutLinks = [];
    dropdownMenus.forEach((menu) => {
      menu.querySelectorAll('a[href]').forEach((a) => {
        if (isLogoutLink(a)) logoutLinks.push(a);
      });
    });

    if (!logoutLinks.length) return;

    const modalEl = ensureModal();

    // If Bootstrap isn't available for some reason, fall back to native confirm.
    const hasBootstrapModal = typeof window.bootstrap !== 'undefined' && typeof window.bootstrap.Modal === 'function';
    if (!hasBootstrapModal) {
      logoutLinks.forEach((a) => {
        if (a.dataset.signoutConfirmBound === '1') return;
        a.dataset.signoutConfirmBound = '1';
        a.addEventListener('click', (e) => {
          e.preventDefault();
          if (window.confirm('Are you sure you want to sign out?')) {
            window.location.href = a.href;
          }
        });
      });
      return;
    }

    const modal = new window.bootstrap.Modal(modalEl, { backdrop: 'static', keyboard: false });
    const confirmBtn = modalEl.querySelector('#' + CONFIRM_BTN_ID);

    let pendingHref = null;

    logoutLinks.forEach((a) => {
      if (a.dataset.signoutConfirmBound === '1') return;
      a.dataset.signoutConfirmBound = '1';

      a.addEventListener('click', (e) => {
        e.preventDefault();
        pendingHref = a.href;
        modal.show();
      });
    });

    if (confirmBtn) {
      confirmBtn.addEventListener('click', () => {
        if (!pendingHref) return;
        window.location.href = pendingHref;
      });
    }

    modalEl.addEventListener('hidden.bs.modal', () => {
      pendingHref = null;
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

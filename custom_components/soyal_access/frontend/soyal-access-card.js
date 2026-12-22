/* SOYAL Access Control dashboard card. Plain JavaScript, no build step.
 * It only shows state and calls HA actions: every safety check stays in the
 * integration. Entities are found by device, so renaming them is harmless. */
(() => {
  const DOMAIN = "soyal_access";
  const TAG = "soyal-access-card";
  const CONTROLS = ["full", "basic", "none"];

  const TEXT = {
    zh: {
      name: "SOYAL 門禁",
      description: "開門、門鎖狀態、最近事件與歷史查詢",
      device: "門禁裝置",
      deviceHelp: "只有一台時可以不選",
      title: "標題（可不填）",
      control: "控制",
      control_full: "完整（狀態、常開、超時保護）",
      control_basic: "只有解鎖",
      control_none: "不顯示",
      show_recent: "最近事件",
      show_history: "歷史查詢",
      noDevice: "找不到門禁裝置。請確認 SOYAL Access Control 整合已載入，或在卡片設定重新選擇裝置。",
      chooseDevice: "有多台門禁裝置，請在卡片設定選擇其中一台。",
      empty: "請在卡片設定至少選擇一個要顯示的區塊。",
      controlTitle: "大門控制與狀態",
      lock: "門鎖狀態",
      unlocking: "解鎖中",
      locked: "未解鎖",
      hold: "常開狀態",
      on: "開啟",
      off: "關閉",
      unknown: "未確認",
      unavailable: "無法使用",
      pulse: "單次開門",
      unlock: "大門解鎖",
      holdOn: "啟用常開",
      holdOff: "解除常開",
      sending: "傳送中…",
      sent: "已送出",
      offline: "門禁控制目前無法使用",
      safety: "常開安全設定",
      protection: "超時保護",
      limit: "時間上限",
      minutes: "分鐘",
      less: "減少時間上限",
      more: "增加時間上限",
      confirmOpen: "確定要開啟大門嗎？",
      confirmHold: "確定啟用常開模式？大門將持續解鎖。",
      confirmProtection: "確定變更常開超時保護設定？",
      cancel: "取消",
      ok: "確定",
      open: "開門",
      failed: "操作失敗：",
      recent: "最近門禁事件",
      noEvents: "尚無門禁事件",
      recentError: "無法讀取門禁紀錄",
      history: "門禁歷史查詢",
      date: "日期",
      previousDay: "前一天",
      nextDay: "後一天",
      person: "人員",
      everyone: "全部人員",
      loading: "查詢中…",
      total: (n) => `共 ${n} 筆`,
      truncated: (n, shown) => `共 ${n} 筆，僅列最新 ${shown} 筆`,
      noResults: "查無符合條件的紀錄",
      queryError: "查詢失敗：",
      user: (id) => `用戶 #${id}`,
      unknownUser: "未知來源",
      unknownDate: "未知日期",
      note_uncertain: ["常開指令結果未確認", "請確認現場門鎖狀態。"],
      note_failed: ["超時保護執行失敗", "請確認門禁設備及通訊狀態。"],
      note_releasing: ["正在解除常開", ""],
      note_disabled: ["超時保護已停用", "常開模式將不會自動解除。"],
      note_expired_pending: ["已超時，等待解除", ""],
      note_active: ["常開計時中", ""],
      note_idle: ["超時保護正常 · 待命", ""],
      note_unknown: ["超時狀態尚未確認", ""],
      remaining: (n, time) => `剩餘 ${n} 分鐘，預計 ${time} 解除。`,
      due: "已達解除期限，等待系統處理。",
      restoreUnsafe: "重啟恢復保護未確認。",
      card_access: "刷卡開門",
      pin_access: "密碼開門",
      egress: "出門按鈕",
      invalid_user_pin: "密碼錯誤",
      ha_pulse_open: "HA 單次開門",
      ha_hold_open: "HA 常開模式",
      ha_release_open: "HA 解除常開",
      ha_hold_open_timeout: "常開超時解除",
      other: "其他事件",
    },
    en: {
      name: "SOYAL access control",
      description: "Door control, lock state, recent events and history",
      device: "Access controller",
      deviceHelp: "Optional when there is only one",
      title: "Title (optional)",
      control: "Controls",
      control_full: "Full (state, hold open, timeout protection)",
      control_basic: "Unlock only",
      control_none: "Hidden",
      show_recent: "Recent events",
      show_history: "History",
      noDevice: "Access controller not found. Check that the SOYAL Access Control integration is loaded, or choose the device again in the card settings.",
      chooseDevice: "There are several access controllers. Choose one in the card settings.",
      empty: "Choose at least one section in the card settings.",
      controlTitle: "Door control",
      lock: "Lock",
      unlocking: "Unlocked",
      locked: "Not unlocked",
      hold: "Hold open",
      on: "On",
      off: "Off",
      unknown: "Unconfirmed",
      unavailable: "Unavailable",
      pulse: "Open once",
      unlock: "Unlock door",
      holdOn: "Hold open",
      holdOff: "Release",
      sending: "Sending…",
      sent: "Sent",
      offline: "Door control is unavailable",
      safety: "Hold open safety",
      protection: "Timeout protection",
      limit: "Time limit",
      minutes: "min",
      less: "Decrease time limit",
      more: "Increase time limit",
      confirmOpen: "Open the door?",
      confirmHold: "Hold the door open? It stays unlocked.",
      confirmProtection: "Change the hold open timeout protection?",
      cancel: "Cancel",
      ok: "OK",
      open: "Open",
      failed: "Failed: ",
      recent: "Recent access events",
      noEvents: "No access events yet",
      recentError: "The access history cannot be read",
      history: "Access history",
      date: "Date",
      previousDay: "Previous day",
      nextDay: "Next day",
      person: "Person",
      everyone: "Everyone",
      loading: "Loading…",
      total: (n) => `${n} events`,
      truncated: (n, shown) => `${n} events, newest ${shown} shown`,
      noResults: "No matching events",
      queryError: "Query failed: ",
      user: (id) => `User #${id}`,
      unknownUser: "Unknown source",
      unknownDate: "Unknown date",
      note_uncertain: ["Hold open result unconfirmed", "Check the lock on site."],
      note_failed: ["Timeout protection failed", "Check the controller and connection."],
      note_releasing: ["Releasing hold open", ""],
      note_disabled: ["Timeout protection is off", "Hold open will not end by itself."],
      note_expired_pending: ["Time is up, waiting to release", ""],
      note_active: ["Hold open timer running", ""],
      note_idle: ["Timeout protection ready", ""],
      note_unknown: ["Timeout state unconfirmed", ""],
      remaining: (n, time) => `${n} min left, releases at ${time}.`,
      due: "Time is up, waiting for the system.",
      restoreUnsafe: "Protection after restart is unconfirmed.",
      card_access: "Card",
      pin_access: "PIN",
      egress: "Exit button",
      invalid_user_pin: "Wrong PIN",
      ha_pulse_open: "HA open once",
      ha_hold_open: "HA hold open",
      ha_release_open: "HA release",
      ha_hold_open_timeout: "Hold open timeout",
      other: "Other event",
    },
  };

  const BLUE = "#65b5ed";
  const ORANGE = "#e5ae57";
  const GREEN = "#72b98c";
  const RED = "var(--error-color, #db4437)";
  const MUTED = "var(--secondary-text-color)";
  const EVENTS = {
    card_access: ["mdi:card-account-details-outline", MUTED],
    pin_access: ["mdi:dialpad", MUTED],
    egress: ["mdi:exit-to-app", MUTED],
    invalid_user_pin: ["mdi:shield-alert-outline", RED],
    ha_pulse_open: ["mdi:door-open", BLUE],
    ha_hold_open: ["mdi:lock-open-variant", ORANGE],
    ha_release_open: ["mdi:lock", GREEN],
    ha_hold_open_timeout: ["mdi:timer-outline", ORANGE],
  };
  const NOTE_COLORS = {
    uncertain: RED,
    failed: RED,
    releasing: ORANGE,
    disabled: ORANGE,
    expired_pending: ORANGE,
    active: ORANGE,
    idle: GREEN,
    unknown: MUTED,
  };

  const STYLE = `
    :host { display: block; }
    ha-card { padding: 16px; color: var(--primary-text-color); }
    [hidden] { display: none !important; }
    h2, h3, h4, p { margin: 0; font-weight: 500; }
    h2 { font-size: 20px; margin-bottom: 16px; }
    h3 { font-size: 16px; }
    h4 { font-size: 14px; color: var(--secondary-text-color); padding: 12px 0 4px; }
    .sections { display: grid; gap: 28px 32px; align-items: start;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); }
    section { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
    .row { display: grid; gap: 10px; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); }
    .tile { background: var(--secondary-background-color); border-radius: 12px; padding: 14px 8px;
      display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center; }
    .tile b { font-weight: 500; }
    button, input, select { font: inherit; color: inherit; }
    button { cursor: pointer; border: 0; -webkit-tap-highlight-color: transparent; }
    button:disabled, input:disabled { cursor: default; opacity: .45; }
    :is(button, input, select, .list):focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
    .action { --tone: ${BLUE}; min-height: 84px; padding: 8px 4px; border-radius: 12px; font-weight: 500;
      display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px;
      background: color-mix(in srgb, var(--tone) 22%, transparent); }
    .action ha-icon { color: var(--tone); }
    .action.big { min-height: 120px; font-size: 18px; --mdc-icon-size: 36px; }
    .box { background: var(--secondary-background-color); border-radius: 12px; padding: 2px 14px; }
    .line { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 56px; white-space: nowrap; }
    .line + .line { border-top: 1px solid var(--divider-color); }
    .switch { width: 52px; height: 44px; background: none; padding: 0; display: flex; align-items: center; }
    .switch span { width: 48px; height: 26px; box-sizing: border-box; border-radius: 13px; padding: 3px;
      background: var(--disabled-text-color, #888); display: flex; }
    .switch i { width: 20px; height: 20px; border-radius: 50%; background: #fff; }
    .switch[aria-checked="true"] span { background: ${GREEN}; justify-content: flex-end; }
    .stepper { display: flex; align-items: center; gap: 6px; }
    .square { width: 44px; height: 44px; flex: none; border-radius: 10px; padding: 0; font-size: 20px;
      background: color-mix(in srgb, var(--primary-text-color) 12%, transparent); }
    .stepper input { width: 58px; padding: 0 4px; text-align: center; -moz-appearance: textfield; }
    .stepper input::-webkit-inner-spin-button { display: none; }
    input, select { height: 44px; box-sizing: border-box; min-width: 0; padding: 0 10px; border-radius: 10px;
      border: 1px solid var(--divider-color); background: var(--card-background-color); font-size: 16px; }
    .field { display: flex; flex-direction: column; gap: 6px; }
    .field label { color: var(--secondary-text-color); }
    .dates { display: flex; gap: 8px; }
    .dates input { flex: 1; }
    .note p + p { color: var(--secondary-text-color); font-weight: 400; }
    .error { color: ${RED}; }
    .muted { color: var(--secondary-text-color); }
    .list { max-height: 440px; overflow-y: auto; }
    .event { display: flex; align-items: center; gap: 10px; min-height: 42px;
      border-bottom: 1px solid var(--divider-color); }
    .event time { color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
    .event ha-icon { flex: none; --mdc-icon-size: 20px; }
    .event b { margin-left: auto; font-weight: 500; text-align: right; overflow-wrap: anywhere; }
    dialog { border: 0; border-radius: 20px; padding: 24px; width: min(360px, calc(100vw - 48px)); box-sizing: border-box;
      background: var(--card-background-color); color: var(--primary-text-color); }
    dialog::backdrop { background: rgba(0, 0, 0, .6); }
    dialog p { font-size: 18px; font-weight: 400; }
    dialog div { display: flex; justify-content: flex-end; gap: 8px; margin-top: 24px; }
    dialog button { min-height: 48px; padding: 0 22px; border-radius: 24px; background: none; font-weight: 500; }
    dialog button.ok { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  `;

  const textFor = (language) => (/^zh/i.test(language || "") ? TEXT.zh : TEXT.en);
  const currentHass = () => document.querySelector("home-assistant")?.hass;

  /** Create an element. Text is always set as text, never parsed as HTML. */
  const el = (tag, props = {}, ...children) => {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
      if (key === "class") node.className = value;
      else if (key === "style") node.style.cssText = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else if (key in node && key !== "list") node[key] = value;
      else node.setAttribute(key, value);
    }
    node.append(...children.filter((child) => child !== null));
    return node;
  };
  const icon = (name, color) => {
    const node = el("ha-icon", { "aria-hidden": "true" });
    node.icon = name;
    if (color) node.style.color = color;
    return node;
  };

  /** Map each controller's device ID to its entity IDs by translation key. */
  const findControllers = (hass) => {
    const devices = new Map();
    for (const entity of Object.values(hass?.entities ?? {})) {
      if (entity.platform !== DOMAIN || !entity.device_id) continue;
      if (!devices.has(entity.device_id)) devices.set(entity.device_id, {});
      devices.get(entity.device_id)[entity.translation_key] = entity.entity_id;
    }
    for (const [id, found] of devices) if (!found.pulse_open) devices.delete(id);
    return devices;
  };

  const dateTimeParts = (value, timeZone) => {
    const parts = {};
    for (const { type, value: text } of new Intl.DateTimeFormat("en-CA", {
      timeZone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    }).formatToParts(value))
      parts[type] = text;
    return [
      `${parts.year}-${parts.month}-${parts.day}`,
      `${parts.hour}:${parts.minute}:${parts.second}`,
    ];
  };

  class SoyalAccessCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._date = null; // null follows today
      this._person = "";
      this._query = 0;
    }

    static getConfigForm() {
      const t = textFor(currentHass()?.language);
      return {
        schema: [
          {
            name: "device_id",
            selector: { device: { integration: DOMAIN, entity: [{ domain: "button" }] } },
          },
          { name: "title", selector: { text: {} } },
          {
            name: "control",
            selector: {
              select: {
                mode: "dropdown",
                options: CONTROLS.map((value) => ({ value, label: t[`control_${value}`] })),
              },
            },
          },
          { name: "show_recent", selector: { boolean: {} } },
          { name: "show_history", selector: { boolean: {} } },
        ],
        computeLabel: ({ name }) => t[name === "device_id" ? "device" : name],
        computeHelper: ({ name }) => (name === "device_id" ? t.deviceHelp : undefined),
      };
    }

    static getStubConfig(hass) {
      const devices = [...findControllers(hass).keys()];
      return {
        ...(devices.length > 1 ? { device_id: devices[0] } : {}),
        control: "full",
        show_recent: true,
        show_history: true,
      };
    }

    getCardSize() {
      return 8;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6, rows: "auto" };
    }

    setConfig(config) {
      if (config.control !== undefined && !CONTROLS.includes(config.control))
        throw new Error(`control: ${CONTROLS.join(" / ")}`);
      this._config = { control: "full", show_recent: true, show_history: true, ...config };
      this._built = null;
      this._update();
    }

    set hass(hass) {
      this._hass = hass;
      this._update();
    }

    /** Set by HA while a dashboard is being edited: never operate the door. */
    set preview(value) {
      this._preview = value;
      this._update();
    }

    connectedCallback() {
      clearInterval(this._timer);
      this._timer = setInterval(() => this._tick(), 10000);
      this._update();
    }

    disconnectedCallback() {
      clearInterval(this._timer);
      clearTimeout(this._limitTimer);
      this._closeDialog?.();
    }

    _tick() {
      if (!this._ids || !this._parts) return;
      this._renderNote();
      if (this._config.show_history && !this._date && this._shownToday !== this._today())
        this._runQuery();
    }

    _today() {
      return dateTimeParts(new Date(), this._hass.config.time_zone)[0];
    }

    _state(key) {
      return this._hass.states[this._ids[key]];
    }

    _usable(key) {
      const state = this._state(key)?.state;
      return state !== undefined && state !== "unavailable";
    }

    _update() {
      if (!this._hass || !this._config) return;
      const controllers = findControllers(this._hass);
      const wanted = this._config.device_id;
      const device = wanted || (controllers.size === 1 ? [...controllers.keys()][0] : null);
      this._ids = controllers.get(device) ?? null;
      this._device = device;
      const t = textFor(this._hass.language);
      this._t = t;

      const problem = this._ids ? null : wanted || !controllers.size ? "noDevice" : "chooseDevice";
      const built = JSON.stringify([this._config, this._hass.language, device, problem]);
      if (built !== this._built) {
        this._built = built;
        this._build(problem);
      }
      if (problem) return;

      this.style.colorScheme = this._hass.themes?.darkMode ? "dark" : "light";
      if (this._config.control !== "none") this._renderControl();
      const events = this._state("access_event_history");
      if (events !== this._events || !this._eventsShown) {
        this._events = events;
        this._eventsShown = true;
        if (this._config.show_recent) this._renderRecent();
        if (this._config.show_history) this._runQuery();
      }
    }

    _build(problem) {
      this._closeDialog?.();
      this._parts = null;
      this._eventsShown = false;
      this._shownToday = null;
      const t = this._t;
      const { control, show_recent, show_history, title } = this._config;
      const card = el("ha-card");
      if (title) card.append(el("h2", {}, title));
      if (problem) {
        card.append(el("p", { class: "error" }, t[problem]));
      } else if (control === "none" && !show_recent && !show_history) {
        card.append(el("p", { class: "muted" }, t.empty));
      } else {
        this._parts = {};
        card.append(
          el(
            "div",
            { class: "sections" },
            control === "none" ? null : this._buildControl(control === "full"),
            show_recent ? this._buildRecent() : null,
            show_history ? this._buildHistory() : null,
          ),
        );
      }
      this.shadowRoot.replaceChildren(el("style", {}, STYLE), card);
    }

    // ---- Control ----------------------------------------------------------

    _buildControl(full) {
      const t = this._t;
      const p = this._parts;
      const action = (key, name, color, run, extra = "") => {
        p[key] = el(
          "button",
          { type: "button", class: `action ${extra}`, onclick: run },
          icon(name),
          el("span"),
        );
        p[key].style.setProperty("--tone", color);
        return p[key];
      };
      p.error = el("p", { class: "error", role: "alert", hidden: true });
      const press = () =>
        this._send("pulse", "button", "press", this._ids.pulse_open);
      if (!full) {
        const confirmed = async () => {
          if (await this._confirm(t.confirmOpen, t.open)) press();
        };
        return el(
          "section",
          {},
          this._config.title ? null : el("h3", {}, t.controlTitle),
          action("pulse", "mdi:door-open", BLUE, confirmed, "big"),
          p.error,
        );
      }

      const tile = (key, label) => {
        p[`${key}Icon`] = icon("mdi:lock");
        p[key] = el("span");
        return el("div", { class: "tile" }, p[`${key}Icon`], el("b", {}, label), p[key]);
      };
      const hold = (service) =>
        this._send(service === "turn_on" ? "holdOn" : "holdOff", "switch", service, this._ids.hold_open);
      p.protection = el(
        "button",
        {
          type: "button",
          class: "switch",
          role: "switch",
          "aria-label": t.protection,
          onclick: async () => {
            if (await this._confirm(t.confirmProtection, t.ok))
              this._send("protection", "switch", "toggle", this._ids.hold_open_timeout_protection);
          },
        },
        el("span", {}, el("i")),
      );
      p.limit = el("input", {
        type: "number",
        inputMode: "numeric",
        "aria-label": t.limit,
        onchange: () => this._setLimit(Number(p.limit.value), 0),
      });
      const step = (delta, label, text) =>
        el(
          "button",
          {
            type: "button",
            class: "square",
            "aria-label": label,
            onclick: () => this._setLimit(Number(p.limit.value) + delta, 700),
          },
          text,
        );
      p.steps = [step(-1, t.less, "−"), step(1, t.more, "+")];
      p.note = el("div", { class: "note" });
      return el(
        "section",
        {},
        el("h3", {}, t.controlTitle),
        el("div", { class: "row" }, tile("lock", t.lock), tile("hold", t.hold)),
        el(
          "div",
          { class: "row" },
          action("pulse", "mdi:door-open", BLUE, press),
          action("holdOn", "mdi:lock-open-variant", ORANGE, async () => {
            if (await this._confirm(t.confirmHold, t.ok)) hold("turn_on");
          }),
          action("holdOff", "mdi:lock", GREEN, () => hold("turn_off")),
        ),
        p.error,
        el("h3", {}, t.safety),
        el(
          "div",
          { class: "box" },
          el("div", { class: "line" }, el("span", {}, t.protection), p.protection),
          el(
            "div",
            { class: "line" },
            el("span", {}, t.limit),
            el("div", { class: "stepper" }, p.steps[0], p.limit, el("span", {}, t.minutes), p.steps[1]),
          ),
        ),
        p.note,
      );
    }

    _renderControl() {
      const t = this._t;
      const p = this._parts;
      const full = this._config.control === "full";
      const button = (key, entity, label) => {
        const phase = this._phase?.key === key ? this._phase.text : null;
        p[key].lastChild.textContent = phase ?? label;
        p[key].disabled = this._preview || !!this._sending || !this._usable(entity);
      };
      button("pulse", "pulse_open", full ? t.pulse : t.unlock);
      const offline = !this._usable("pulse_open");
      const error = this._error ?? (offline ? t.offline : "");
      p.error.hidden = !error;
      if (p.error.textContent !== error) p.error.textContent = error;
      if (!full) return;

      button("holdOn", "hold_open", t.holdOn);
      button("holdOff", "hold_open", t.holdOff);
      const show = (key, entity, on, off) => {
        const state = this._state(entity)?.state;
        const [text, name, color] =
          state === "on"
            ? on
            : state === "off"
              ? off
              : [state === "unknown" ? t.unknown : t.unavailable, "mdi:help-circle-outline", MUTED];
        p[key].textContent = text;
        p[key].style.color = color;
        p[`${key}Icon`].icon = name;
        p[`${key}Icon`].style.color = color;
      };
      show(
        "lock",
        "unlock_output",
        [t.unlocking, "mdi:lock-open-variant", RED],
        [t.locked, "mdi:lock", MUTED],
      );
      show("hold", "hold_open", [t.on, "mdi:door-open", ORANGE], [t.off, "mdi:door-closed", MUTED]);

      const protection = this._state("hold_open_timeout_protection")?.state;
      p.protection.setAttribute("aria-checked", String(protection === "on"));
      p.protection.disabled =
        this._preview || !!this._sending || !["on", "off"].includes(protection);
      const limit = this._state("hold_open_timeout");
      const usable = this._usable("hold_open_timeout");
      for (const node of [p.limit, ...p.steps]) node.disabled = this._preview || !usable;
      if (limit) {
        p.limit.min = limit.attributes.min;
        p.limit.max = limit.attributes.max;
        // Keep what is being typed or is about to be sent.
        if (!this._limitTimer && this.shadowRoot.activeElement !== p.limit)
          p.limit.value = usable ? Number(limit.state) : "";
      }
      this._renderNote();
    }

    _renderNote() {
      const note = this._parts?.note;
      if (!note) return;
      const t = this._t;
      const attributes = this._state("hold_open")?.attributes ?? {};
      let status = attributes.timeout_status;
      if (!(status in NOTE_COLORS)) status = "unknown";
      const protection = this._state("hold_open_timeout_protection")?.state;
      if (protection === "off" && !["uncertain", "failed", "releasing"].includes(status))
        status = "disabled";
      let [title, detail] = t[`note_${status}`];
      if (status === "active" && attributes.hold_open_deadline) {
        const deadline = new Date(attributes.hold_open_deadline);
        const left = Math.ceil((deadline - Date.now()) / 60000);
        detail =
          left > 0
            ? t.remaining(left, dateTimeParts(deadline, this._hass.config.time_zone)[1].slice(0, 5))
            : t.due;
      }
      const key = [title, detail, attributes.timeout_restore_safe].join("|");
      if (note.dataset.key === key) return;
      note.dataset.key = key;
      note.replaceChildren(
        ...[
          el("p", { style: `color: ${NOTE_COLORS[status]}` }, title),
          detail ? el("p", {}, detail) : null,
          attributes.timeout_restore_safe === false
            ? el("p", { class: "error" }, t.restoreUnsafe)
            : null,
        ].filter(Boolean),
      );
    }

    _setLimit(value, delay) {
      const p = this._parts;
      const { min, max } = this._state("hold_open_timeout").attributes;
      if (!Number.isFinite(value) || p.limit.value === "") {
        this._renderControl();
        return;
      }
      const minutes = Math.min(max, Math.max(min, Math.round(value)));
      p.limit.value = minutes;
      clearTimeout(this._limitTimer);
      const entity = this._ids.hold_open_timeout;
      this._limitTimer = setTimeout(async () => {
        try {
          await this._call("number", "set_value", { value: minutes }, entity);
        } catch (err) {
          this._error = this._t.failed + (err?.message ?? err);
        }
        this._limitTimer = null;
        this._update();
      }, delay);
    }

    _call(domain, service, data, entity_id) {
      return this._hass.callWS({
        type: "call_service",
        domain,
        service,
        service_data: data,
        target: { entity_id },
      });
    }

    /** Send one door operation. A second one waits until HA has answered. */
    async _send(key, domain, service, entity) {
      if (this._sending || this._preview) return;
      const t = this._t;
      clearTimeout(this._phaseTimer);
      this._sending = true;
      this._error = null;
      this._phase = { key, text: t.sending };
      this._update();
      try {
        await this._call(domain, service, {}, entity);
        this._phase = { key, text: t.sent };
        this._phaseTimer = setTimeout(() => {
          this._phase = null;
          this._update();
        }, 2500);
      } catch (err) {
        this._phase = null;
        this._error = t.failed + (err?.message ?? err);
      }
      this._sending = false;
      this._update();
    }

    _confirm(message, accept) {
      this._closeDialog?.();
      return new Promise((resolve) => {
        const done = (result) => {
          if (!this._closeDialog) return;
          this._closeDialog = null;
          dialog.remove();
          resolve(result);
        };
        const dialog = el(
          "dialog",
          {
            "aria-label": message,
            onclose: () => done(false),
            onclick: (event) => event.target === dialog && done(false),
          },
          el("p", {}, message),
          el(
            "div",
            {},
            el("button", { type: "button", onclick: () => done(false) }, this._t.cancel),
            el("button", { type: "button", class: "ok", onclick: () => done(true) }, accept),
          ),
        );
        this._closeDialog = () => done(false);
        this.shadowRoot.append(dialog);
        dialog.showModal();
      });
    }

    // ---- Events -----------------------------------------------------------

    _eventTime(event) {
      const local = event.local_time ?? event.event_time_local;
      if (local) return [local.slice(0, 10), local.slice(11, 19)];
      const received = new Date(event.received_at);
      return Number.isNaN(received.getTime())
        ? [null, "--:--:--"]
        : dateTimeParts(received, this._hass.config.time_zone);
    }

    _eventRow(event) {
      const t = this._t;
      const kind = event.event_type;
      const [name, color] = EVENTS[kind] ?? ["mdi:help-circle-outline", MUTED];
      let who = "";
      if (event.source === "ha") who = event.user_name || t.unknownUser;
      else if (
        !["egress", "invalid_user_pin"].includes(kind) &&
        ![null, undefined, -1, 65535].includes(event.user_address)
      )
        who = event.user_name || t.user(event.user_address);
      return el(
        "div",
        { class: "event", role: "listitem" },
        el("time", {}, this._eventTime(event)[1]),
        icon(name, color),
        el("span", kind === "invalid_user_pin" ? { class: "error" } : {}, EVENTS[kind] ? t[kind] : t.other),
        el("b", {}, who),
      );
    }

    _buildRecent() {
      this._parts.recent = el("div", {
        class: "list",
        role: "list",
        tabIndex: 0,
        "aria-label": this._t.recent,
      });
      return el("section", {}, el("h3", {}, this._t.recent), this._parts.recent);
    }

    _renderRecent() {
      const t = this._t;
      const list = this._parts.recent;
      if (!this._events || this._events.state === "unavailable") {
        list.replaceChildren(el("p", { class: "error" }, t.recentError));
        return;
      }
      const events = (this._events.attributes.events ?? []).slice(0, 40);
      const nodes = [];
      let last;
      for (const event of events) {
        const day = this._eventTime(event)[0];
        if (day !== last) nodes.push(el("h4", {}, day?.replaceAll("-", "/") ?? t.unknownDate));
        last = day;
        nodes.push(this._eventRow(event));
      }
      list.replaceChildren(...(nodes.length ? nodes : [el("p", { class: "muted" }, t.noEvents)]));
    }

    // ---- History ----------------------------------------------------------

    _buildHistory() {
      const t = this._t;
      const p = this._parts;
      const shift = (days) => {
        const day = new Date(`${this._date ?? this._today()}T00:00:00Z`);
        day.setUTCDate(day.getUTCDate() + days);
        this._setDate(day.toISOString().slice(0, 10));
      };
      const arrow = (days, label, text) =>
        el(
          "button",
          { type: "button", class: "square", "aria-label": label, onclick: () => shift(days) },
          text,
        );
      p.date = el("input", {
        type: "date",
        id: "date",
        required: true,
        value: this._date ?? this._today(),
        onchange: () => this._setDate(p.date.value),
      });
      p.person = el("select", {
        id: "person",
        onchange: () => {
          this._person = p.person.value;
          this._runQuery();
        },
      });
      this._renderPeople([]);
      p.summary = el("p", { "aria-live": "polite" }, t.loading);
      p.results = el("div", {
        class: "list",
        role: "list",
        tabIndex: 0,
        "aria-label": t.history,
        hidden: true,
      });
      return el(
        "section",
        {},
        el("h3", {}, t.history),
        el(
          "div",
          { class: "field" },
          el("label", { htmlFor: "date" }, t.date),
          el("div", { class: "dates" }, arrow(-1, t.previousDay, "‹"), p.date, arrow(1, t.nextDay, "›")),
        ),
        el("div", { class: "field" }, el("label", { htmlFor: "person" }, t.person), p.person),
        p.summary,
        p.results,
      );
    }

    _setDate(date) {
      if (!date) return;
      this._date = date === this._today() ? null : date;
      this._runQuery();
    }

    _renderPeople(users) {
      const t = this._t;
      const options = [["", t.everyone]];
      for (const user of users)
        options.push([String(user.user_address), user.name || t.user(user.user_address)]);
      if (!options.some(([value]) => value === this._person))
        options.push([this._person, t.user(this._person)]);
      const key = JSON.stringify(options);
      const select = this._parts.person;
      if (select.dataset.key !== key) {
        select.dataset.key = key;
        select.replaceChildren(...options.map(([value, text]) => el("option", { value }, text)));
      }
      select.value = this._person;
    }

    async _runQuery() {
      const t = this._t;
      const parts = this._parts;
      const query = ++this._query;
      const today = this._today();
      const date = this._date ?? today;
      this._shownToday = today;
      if (this.shadowRoot.activeElement !== parts.date || this._date) parts.date.value = date;
      const device = this._hass.devices[this._device];
      const data = {
        config_entry_id: device?.primary_config_entry ?? device?.config_entries?.[0],
        start_date: date,
        end_date: date,
      };
      if (this._person !== "") data.user_address = Number(this._person);
      let result;
      let error;
      try {
        const reply = await this._hass.callWS({
          type: "call_service",
          domain: DOMAIN,
          service: "query_history",
          service_data: data,
          return_response: true,
        });
        result = reply.response;
      } catch (err) {
        error = err?.message ?? String(err);
      }
      // A newer query or a rebuilt card replaces this answer.
      if (query !== this._query || parts !== this._parts) return;
      parts.summary.className = error ? "error" : "";
      if (error) {
        parts.summary.textContent = t.queryError + error;
        parts.results.hidden = true;
        return;
      }
      this._renderPeople(result.users);
      parts.summary.textContent = !result.total
        ? t.noResults
        : result.truncated
          ? t.truncated(result.total, result.events.length)
          : t.total(result.total);
      parts.results.hidden = !result.total;
      parts.results.replaceChildren(...result.events.map((event) => this._eventRow(event)));
    }
  }

  /* HA replaces window.customElements while it starts. An element defined
   * before that is lost, so wait until HA has defined its own root element. */
  const define = (attempts) => {
    if (customElements.get(TAG)) return;
    if (customElements.get("home-assistant") || attempts <= 0)
      customElements.define(TAG, SoyalAccessCard);
    else setTimeout(define, 50, attempts - 1);
  };
  define(400);

  window.customCards = window.customCards || [];
  if (!window.customCards.some((card) => card.type === TAG)) {
    const t = textFor(navigator.language);
    window.customCards.push({
      type: TAG,
      name: t.name,
      description: t.description,
      preview: true,
      documentationURL: "https://github.com/JK0526/ha-soyal-access#readme",
    });
  }
})();

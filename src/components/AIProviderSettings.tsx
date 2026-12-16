import { useEffect, useState } from "react";
import { RefreshCw, Save, Sparkles } from "lucide-react";
import { api } from "../api";
import type { AIModelOption, AISettingsResponse } from "../types";

const providers: Array<{
  id: AISettingsResponse["provider"];
  label: string;
}> = [
  { id: "openai", label: "OpenAI" },
  { id: "anthropic", label: "Anthropic" },
  { id: "gemini", label: "Google Gemini" },
  { id: "xai", label: "xAI" },
  { id: "deepseek", label: "DeepSeek" },
  { id: "custom", label: "Custom OpenAI-compatible" },
];

const tones: Array<{
  id: AISettingsResponse["tone"];
  label: string;
  description: string;
}> = [
  { id: "formal", label: "Formal", description: "Polished, professional, and direct." },
  { id: "casual", label: "Casual", description: "Friendly, relaxed, and conversational." },
  { id: "super_memes", label: "Super memes", description: "Extremely informal, slangy, and meme-heavy." },
  { id: "great_wizard", label: "Great wizard", description: "A wise arcane guide, with clear technical answers." },
];

export function AIProviderSettings() {
  const [settings, setSettings] = useState<AISettingsResponse>();
  const [provider, setProvider] = useState<AISettingsResponse["provider"]>("openai");
  const [customBaseUrl, setCustomBaseUrl] = useState("");
  const [customModelId, setCustomModelId] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [customIsFree, setCustomIsFree] = useState(false);
  const [freeOnly, setFreeOnly] = useState(false);
  const [models, setModels] = useState<AIModelOption[]>([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [tone, setTone] = useState<AISettingsResponse["tone"]>("casual");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savingModel, setSavingModel] = useState(false);
  const [savingTone, setSavingTone] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function refreshModels(filterFree = freeOnly) {
    setRefreshing(true);
    setError("");
    setSuccess("");
    try {
      const result = await api.aiModels(filterFree);
      setModels(result.models);
    } catch (reason) {
      setModels([]);
      setError(reason instanceof Error ? reason.message : "Unable to load models");
    } finally {
      setRefreshing(false);
    }
  }

  useEffect(() => {
    async function load() {
      setLoading(true);
      setError("");
      try {
        const config = await api.aiSettings();
        if (
          !providers.some((item) => item.id === config.provider)
          || typeof config.custom_base_url !== "string"
          || typeof config.has_api_key !== "boolean"
          || typeof config.custom_is_free !== "boolean"
          || !tones.some((item) => item.id === config.tone)
        ) {
          throw new Error(
            "The backend is out of date. Restart CodeAtlas to load the provider settings.",
          );
        }
        setSettings(config);
        setProvider(config.provider);
        setCustomBaseUrl(config.custom_base_url);
        setCustomModelId(config.provider === "custom" ? config.model : "");
        setCustomIsFree(config.custom_is_free);
        setSelectedModel(config.model);
        setTone(config.tone);
        if (config.configured) {
          const result = await api.aiModels(false);
          setModels(result.models);
        }
      } catch (reason) {
        setError(reason instanceof Error ? reason.message : "Unable to load AI settings");
      } finally {
        setLoading(false);
      }
    }
    void load();
  }, []);

  async function saveProvider(clearApiKey = false) {
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const updated = await api.saveAISettings({
        provider,
        ...(provider === "custom" ? { custom_base_url: customBaseUrl } : {}),
        ...(apiKey.trim() && !clearApiKey ? { api_key: apiKey.trim() } : {}),
        ...(clearApiKey ? { clear_api_key: true } : {}),
        custom_is_free: provider === "custom" && customIsFree,
        ...(provider === "custom" && customModelId.trim()
          ? { model: customModelId.trim() }
          : {}),
      });
      setSettings(updated);
      setSelectedModel(updated.model);
      setCustomModelId(updated.provider === "custom" ? updated.model : "");
      setApiKey("");
      setModels([]);
      if (updated.configured) {
        await refreshModels(freeOnly);
      }
      setSuccess(clearApiKey ? "Saved API key removed." : "Provider settings saved securely.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to save provider settings");
    } finally {
      setSaving(false);
    }
  }

  async function saveModel() {
    setSavingModel(true);
    setError("");
    setSuccess("");
    try {
      const updated = await api.saveAIModel(selectedModel);
      setSettings(updated);
      setCustomModelId(updated.provider === "custom" ? updated.model : "");
      setSuccess(`AI requests will use ${updated.model}.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to save AI model");
    } finally {
      setSavingModel(false);
    }
  }

  async function saveTone() {
    setSavingTone(true);
    setError("");
    setSuccess("");
    try {
      const updated = await api.saveAITone(tone);
      setSettings(updated);
      setTone(updated.tone);
      setSuccess(`Astra will use the ${tones.find((item) => item.id === updated.tone)?.label} style.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to save Astra's speaking style");
    } finally {
      setSavingTone(false);
    }
  }

  const providerChanged = provider !== settings?.provider;
  const canLoadModels = Boolean(settings?.configured) && !providerChanged;
  const selectedModelAvailable = models.some((model) => model.id === selectedModel);

  return (
    <section className="ai-model-settings">
      <div className="ai-model-heading">
        <Sparkles size={18} />
        <div>
          <strong>AI provider</strong>
          <p>Choose a provider and model for CodeAtlas explanations and architecture questions.</p>
        </div>
      </div>

      <div className="ai-provider-form">
        <label htmlFor="ai-provider-select">Provider</label>
        <select
          id="ai-provider-select"
          value={provider}
          onChange={(event) => {
            const selected = providers.find((item) => item.id === event.target.value);
            if (!selected) return;
            setProvider(selected.id);
            setCustomModelId(
              selected.id === "custom" && settings?.provider === "custom"
                ? settings.model
                : "",
            );
            setModels([]);
            setSelectedModel("");
            setSuccess("");
            if (settings) setError("");
          }}
          disabled={loading || saving}
        >
          {providers.map((item) => (
            <option key={item.id} value={item.id}>{item.label}</option>
          ))}
        </select>

        {provider === "custom" && (
          <>
            <label htmlFor="ai-custom-url">OpenAI-compatible base URL</label>
            <input
              id="ai-custom-url"
              type="url"
              value={customBaseUrl}
              onChange={(event) => setCustomBaseUrl(event.target.value)}
              placeholder="http://127.0.0.1:1234/v1"
              autoComplete="url"
              disabled={loading || saving}
            />
            <label htmlFor="ai-custom-model">Model ID</label>
            <input
              id="ai-custom-model"
              type="text"
              value={customModelId}
              onChange={(event) => setCustomModelId(event.target.value)}
              placeholder="Model ID from your local server"
              autoComplete="off"
              disabled={loading || saving}
            />
            <label htmlFor="ai-custom-free" className="ai-provider-checkbox">
              <input
                id="ai-custom-free"
                type="checkbox"
                checked={customIsFree}
                onChange={(event) => setCustomIsFree(event.target.checked)}
                disabled={loading || saving}
              />
              This endpoint is free or running locally
            </label>
          </>
        )}

        <label htmlFor="ai-provider-key">API key</label>
        <input
          id="ai-provider-key"
          type="password"
          value={apiKey}
          onChange={(event) => setApiKey(event.target.value)}
          placeholder={
            settings?.provider === provider && settings.has_api_key
              ? "Saved securely — leave blank to keep"
              : provider === "custom"
                ? "Optional for local endpoints"
                : "Enter provider API key"
          }
          autoComplete="new-password"
          disabled={loading || saving}
        />
        <small className="ai-provider-security">
          Keys are saved in the computer&apos;s secure credential store and are never sent back to the browser.
        </small>
        <button
          type="button"
          onClick={() => void saveProvider()}
          disabled={loading || saving || (provider === "custom" && !customBaseUrl.trim())}
        >
          <Save size={14} />
          {saving ? "Saving..." : "Save provider"}
        </button>
        {settings?.provider === provider && settings.has_api_key && (
          <button
            className="settings-secondary-button"
            type="button"
            onClick={() => void saveProvider(true)}
            disabled={loading || saving || Boolean(apiKey.trim())}
          >
            Remove saved key
          </button>
        )}
      </div>

      <div className="ai-tone-controls">
        <div>
          <label htmlFor="ai-tone-select">Astra&apos;s speaking style</label>
          <p>Choose how Astra speaks. Evidence and technical accuracy stay the same.</p>
        </div>
        <div className="ai-tone-actions">
          <select
            id="ai-tone-select"
            value={tone}
            onChange={(event) => {
              const selected = tones.find((item) => item.id === event.target.value);
              if (selected) setTone(selected.id);
              setSuccess("");
            }}
            disabled={loading || savingTone}
          >
            {tones.map((item) => (
              <option key={item.id} value={item.id}>{item.label}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => void saveTone()}
            disabled={loading || savingTone || tone === settings?.tone}
          >
            <Save size={14} />
            {savingTone ? "Saving..." : "Save style"}
          </button>
        </div>
        <small>{tones.find((item) => item.id === tone)?.description}</small>
      </div>

      <div className="ai-model-controls">
        <label htmlFor="ai-model-select">Available models</label>
        <div className="ai-model-actions">
          <select
            id="ai-model-select"
            value={selectedModel}
            onChange={(event) => {
              setSelectedModel(event.target.value);
              setSuccess("");
            }}
            disabled={loading || refreshing || !canLoadModels || models.length === 0}
          >
            {selectedModel && !selectedModelAvailable && (
              <option value={selectedModel}>{selectedModel} (not currently available)</option>
            )}
            {models.map((model) => (
              <option key={model.id} value={model.id}>
                {model.id} ({model.free_status})
              </option>
            ))}
          </select>
          <button
            className="settings-secondary-button"
            type="button"
            onClick={() => void refreshModels()}
            disabled={loading || refreshing || !canLoadModels}
          >
            <RefreshCw size={14} className={refreshing ? "spinning" : ""} />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => void saveModel()}
            disabled={loading || savingModel || !canLoadModels || !selectedModelAvailable}
          >
            <Save size={14} />
            {savingModel ? "Saving..." : "Use model"}
          </button>
        </div>
        <label htmlFor="ai-free-only" className="ai-provider-checkbox">
          <input
            id="ai-free-only"
            type="checkbox"
            checked={freeOnly}
            onChange={(event) => {
              const checked = event.target.checked;
              setFreeOnly(checked);
              if (canLoadModels) void refreshModels(checked);
            }}
            disabled={loading || !canLoadModels}
          />
          Show only models identified as free
        </label>
      </div>

      {!loading && !settings?.configured && (
        <p className="ai-model-note" role="status">
          Save a provider and its API key, or configure a custom local endpoint, to load models.
        </p>
      )}
      {!loading && canLoadModels && models.length === 0 && !error && (
        <p className="ai-model-note" role="status">
          No models match this filter. Free-tier status is shown only when it can be identified reliably.
        </p>
      )}
      {error && <p className="ai-model-error" role="alert">{error}</p>}
      {success && <p className="ai-model-success" role="status">{success}</p>}
      <small>
        Unknown pricing is excluded from the free-only list; provider quotas and regional availability may apply.
      </small>
    </section>
  );
}

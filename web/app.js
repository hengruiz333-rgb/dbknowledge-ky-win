const { createApp, ref, computed, onMounted, nextTick } = Vue;

marked.setOptions({ breaks: true, gfm: true });

createApp({
  setup() {
    const searchInput = ref(null);
    const chatInput = ref(null);
    const chatWindow = ref(null);

    const activeTab = ref("search");

    const settingsOpen = ref(false);
    const apiBase = ref(localStorage.getItem("ai_api_base") || "http://localhost:8000");
    const chatEndpoint = ref(localStorage.getItem("ai_chat_endpoint") || "/chat");
    const searchEndpoint = ref(localStorage.getItem("ai_search_endpoint") || "/search");
    const provider = ref(localStorage.getItem("ai_provider") || "claude");
    const model = ref(localStorage.getItem("ai_model") || "");
    const useRemoteSearch = ref(localStorage.getItem("ai_use_remote_search") !== "false");

    const knowledgeItems = ref([]);
    const indexUpdated = ref("未知");

    const searchQuery = ref("");
    const searchResults = ref([]);
    const searchStatus = ref("本地索引");
    const searchChips = ["考勤", "员工", "系统", "存储过程", "表结构"];

    const projects = ref([]);
    const activeProjectId = ref("");
    const selectedProjectId = ref("");
    const projectModalOpen = ref(false);
    const projectStatus = ref("未加载项目");
    const projectForm = ref({
      name: "",
      db_type: "sqlserver",
      db_host: "",
      db_port: "1433",
      db_name: "",
      db_user: "",
      db_password: "",
    });

    const messages = ref([
      {
        id: crypto.randomUUID(),
        role: "assistant",
        roleLabel: "AI 助手",
        content: "你好！我可以帮你检索知识库或回答业务问题。",
      },
    ]);
    const chatDraft = ref("");
    const chatLoading = ref(false);
    const chatStatus = ref("等待输入");
    const chatMode = ref("rag");       // "rag" | "agent"
    const agentSessionId = ref("");

    const setChatMode = (mode) => {
      chatMode.value = mode;
      chatStatus.value = mode === "agent" ? "Agent 模式" : "等待输入";
    };

    const providerLabel = computed(() => {
      if (provider.value === "claude") return "Claude";
      if (provider.value === "codex") return "Codex";
      return "自定义";
    });

    const activeProjectName = computed(() => {
      const project = projects.value.find((item) => item.id === activeProjectId.value);
      return project ? project.name : "未配置";
    });

    const projectApiBase = () => (apiBase.value || "http://localhost:8000").replace(/\/$/, "");

    const fillProjectForm = (project) => {
      projectForm.value = {
        name: project?.name || "",
        db_type: project?.db_type || "sqlserver",
        db_host: project?.db_host || "",
        db_port: project?.db_port || "1433",
        db_name: project?.db_name || "",
        db_user: project?.db_user || "",
        db_password: "",
      };
    };

    const toggleSettings = () => {
      settingsOpen.value = !settingsOpen.value;
    };

    const saveSettings = () => {
      localStorage.setItem("ai_api_base", apiBase.value.trim());
      localStorage.setItem("ai_chat_endpoint", chatEndpoint.value.trim());
      localStorage.setItem("ai_search_endpoint", searchEndpoint.value.trim());
      localStorage.setItem("ai_provider", provider.value);
      localStorage.setItem("ai_model", model.value.trim());
      localStorage.setItem("ai_use_remote_search", String(useRemoteSearch.value));
      searchStatus.value = apiBase.value ? "后端检索" : "本地索引";
      projectStatus.value = "AI 设置已保存";
    };

    const resetSession = () => {
      messages.value = [
        {
          id: crypto.randomUUID(),
          role: "assistant",
          roleLabel: "AI 助手",
          content: "会话已重置。告诉我你想检索或咨询的主题。",
        },
      ];
    };

    const focusSearch = () => {
      activeTab.value = "search";
      nextTick(() => {
        searchInput.value?.focus();
      });
    };

    const focusChat = () => {
      activeTab.value = "chat";
      nextTick(() => {
        chatInput.value?.focus();
      });
    };

    const switchTab = (tab) => {
      activeTab.value = tab;
      nextTick(() => {
        if (tab === "search") searchInput.value?.focus();
        else chatInput.value?.focus();
      });
    };

    const applyChip = (chip) => {
      activeTab.value = "search";
      searchQuery.value = chip;
      performSearch();
    };

    const copyPath = async (path) => {
      try {
        await navigator.clipboard.writeText(path);
        searchStatus.value = "路径已复制";
        setTimeout(() => {
          searchStatus.value = apiBase.value && useRemoteSearch.value ? "后端检索" : "本地索引";
        }, 1200);
      } catch (error) {
        searchStatus.value = "复制失败";
      }
    };

    const loadProjects = async () => {
      try {
        const resp = await fetch(`${projectApiBase()}/api/projects`);
        if (!resp.ok) throw new Error("load_failed");
        const data = await resp.json();
        projects.value = data.projects || [];
        activeProjectId.value = data.active_project_id || "";
        if (selectedProjectId.value) {
          const selected = projects.value.find((item) => item.id === selectedProjectId.value);
          if (!selected) selectedProjectId.value = "";
        }
        projectStatus.value = activeProjectId.value
          ? `已加载项目：${activeProjectName.value}`
          : "未配置项目";
      } catch (error) {
        projectStatus.value = "项目加载失败";
      }
    };

    const openProjectModal = (projectId = "") => {
      selectedProjectId.value = projectId;
      const current = projects.value.find((item) => item.id === projectId);
      fillProjectForm(current);
      projectModalOpen.value = true;
      projectStatus.value = projectId ? `正在配置项目：${current?.name || ""}` : "正在新建项目";
    };

    const closeProjectModal = () => {
      projectModalOpen.value = false;
      selectedProjectId.value = "";
      fillProjectForm(null);
    };

    const newProject = () => {
      openProjectModal();
    };

    const validateProjectForm = () => {
      const form = projectForm.value;
      return form.name.trim() && form.db_host.trim() && form.db_port.trim() && form.db_name.trim() && form.db_user.trim();
    };

    const testProjectConnection = async () => {
      if (!validateProjectForm()) {
        projectStatus.value = "请先填写完整的数据库连接信息";
        return;
      }
      projectStatus.value = "正在测试连接...";
      try {
        const resp = await fetch(`${projectApiBase()}/api/projects/test-connection`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(projectForm.value),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || "连接失败");
        projectStatus.value = `连接成功：${data.detail}`;
      } catch (error) {
        projectStatus.value = `连接失败：${error.message}`;
      }
    };

    const saveProject = async () => {
      if (!validateProjectForm()) {
        projectStatus.value = "请先填写完整的数据库连接信息";
        return;
      }
      projectStatus.value = "正在保存项目...";
      try {
        const isUpdate = !!selectedProjectId.value;
        const url = isUpdate
          ? `${projectApiBase()}/api/projects/${selectedProjectId.value}`
          : `${projectApiBase()}/api/projects`;
        const resp = await fetch(url, {
          method: isUpdate ? "PUT" : "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(projectForm.value),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || "保存失败");
        selectedProjectId.value = data.project.id;
        await loadProjects();
        projectModalOpen.value = false;
        projectStatus.value = `项目已保存：${data.project.name}`;
      } catch (error) {
        projectStatus.value = `保存失败：${error.message}`;
      }
    };

    const activateProject = async (projectId = selectedProjectId.value) => {
      if (!projectId) {
        projectStatus.value = "请先选择项目";
        return;
      }
      projectStatus.value = "正在切换项目...";
      try {
        const resp = await fetch(`${projectApiBase()}/api/projects/${projectId}/activate`, {
          method: "POST",
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || "切换失败");
        activeProjectId.value = data.active_project_id;
        selectedProjectId.value = projectId;
        projectStatus.value = `当前项目已切换为：${activeProjectName.value}`;
      } catch (error) {
        projectStatus.value = `切换失败：${error.message}`;
      }
    };

    const deleteProject = async (projectId = selectedProjectId.value) => {
      if (!projectId) {
        projectStatus.value = "请先选择项目";
        return;
      }
      if (!window.confirm("确定删除这个项目吗？")) return;
      projectStatus.value = "正在删除项目...";
      try {
        const resp = await fetch(`${projectApiBase()}/api/projects/${projectId}`, {
          method: "DELETE",
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || "删除失败");
        if (selectedProjectId.value === projectId) {
          selectedProjectId.value = "";
          fillProjectForm(null);
        }
        projectModalOpen.value = false;
        projectStatus.value = "项目已删除";
        await loadProjects();
      } catch (error) {
        projectStatus.value = `删除失败：${error.message}`;
      }
    };

    const generateDoc = async (item) => {
      if (!apiBase.value) {
        searchStatus.value = "请先配置后端 API 地址";
        return;
      }
      const docType = item.path.includes("procedures") ? "procedure" : "table";
      const name = item.name;
      searchStatus.value = `正在生成 ${name} 文档...`;
      try {
        const url = `${apiBase.value.replace(/\/$/, "")}/generate-doc`;
        const resp = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, doc_type: docType, model: model.value || undefined }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || "生成失败");
        searchStatus.value = `✓ ${data.message}`;
        messages.value.push({
          id: crypto.randomUUID(),
          role: "assistant",
          roleLabel: "AI 助手",
          content: `✅ **文档已生成并保存**\n\n- 文件路径：\`${data.path}\`\n- index.md 已自动更新\n- 已自动 git commit`,
        });
        await nextTick();
        chatWindow.value.scrollTop = chatWindow.value.scrollHeight;
      } catch (error) {
        searchStatus.value = `生成失败：${error.message}`;
      }
    };

    const loadIndex = async () => {
      try {
        const base = apiBase.value ? apiBase.value.replace(/\/$/, "") : "http://localhost:8000";
        const resp = await fetch(`${base}/api/index`);
        if (resp.ok) {
          const data = await resp.json();
          knowledgeItems.value = data.items || [];
          searchStatus.value = "后端索引";
          performSearch();
          return;
        }
      } catch (_) {}

      try {
        const response = await fetch("/static/../index.md");
        if (!response.ok) throw new Error("not found");
        const text = await response.text();
        const items = [];
        let currentCategory = "未分类";
        let currentGroup = "未分组";

        text.split(/\r?\n/).forEach((line) => {
          if (line.startsWith("## ")) currentCategory = line.replace("##", "").trim();
          if (line.startsWith("### ")) currentGroup = line.replace("###", "").trim();
          const match = line.match(/\|\s*([^|]+)\s*\|\s*([^|]+)\s*\|\s*\[[^\]]+\]\(([^)]+)\)\s*\|/);
          if (match) {
            items.push({
              name: match[1].trim(),
              desc: match[2].trim(),
              path: match[3].trim(),
              category: currentCategory,
              group: currentGroup,
            });
          }
        });

        knowledgeItems.value = items;
        const updated = text.match(/最后更新[:：]\s*([0-9-]+)/);
        if (updated) indexUpdated.value = updated[1];
        performSearch();
      } catch (error) {
        searchStatus.value = "索引读取失败";
      }
    };

    const localSearch = (query) => {
      const q = query.toLowerCase();
      return knowledgeItems.value.filter((item) => {
        return (
          item.name.toLowerCase().includes(q) ||
          item.desc.toLowerCase().includes(q) ||
          item.path.toLowerCase().includes(q) ||
          item.category.toLowerCase().includes(q) ||
          item.group.toLowerCase().includes(q)
        );
      });
    };

    const remoteSearch = async (query) => {
      const payload = {
        query,
        provider: provider.value,
        model: model.value || undefined,
      };
      const url = `${apiBase.value.replace(/\/$/, "")}${searchEndpoint.value}`;
      const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) throw new Error("search_failed");
      return await response.json();
    };

    const performSearch = async () => {
      const query = searchQuery.value.trim();
      if (!query) {
        searchResults.value = knowledgeItems.value.slice(0, 20);
        return;
      }
      searchStatus.value = "检索中...";
      if (apiBase.value && useRemoteSearch.value) {
        try {
          const data = await remoteSearch(query);
          searchResults.value = data.results || [];
          searchStatus.value = "后端检索";
          return;
        } catch (error) {
          searchStatus.value = "后端不可用，已切换本地检索";
        }
      }
      searchResults.value = localSearch(query);
      searchStatus.value = "本地索引";
    };

    const mockReply = (question) => {
      const related = localSearch(question).slice(0, 3);
      if (related.length === 0) {
        return "当前为本地演示模式。未命中索引，可尝试在设置中配置后端 AI 与数据库项目。";
      }
      const list = related.map((item) => `- ${item.name} (${item.path})`).join("\n");
      return `我在本地索引中找到了这些可能相关的条目：\n${list}\n\n如果你需要更深入的回答，可以连接后端 AI 服务。`;
    };

    const sendMessage = async () => {
      const content = chatDraft.value.trim();
      if (!content || chatLoading.value) return;

      messages.value.push({
        id: crypto.randomUUID(),
        role: "user",
        roleLabel: "你",
        content,
      });
      chatDraft.value = "";
      chatLoading.value = true;
      chatStatus.value = chatMode.value === "agent" ? "Agent 执行中..." : "生成中...";

      if (chatMode.value === "agent" && apiBase.value) {
        await _sendAgentMessage(content);
        return;
      }

      // RAG 模式
      if (apiBase.value) {
        try {
          await _streamRagMessage();
          return;
        } catch (error) {
          chatStatus.value = "后端不可用，已切换演示模式";
        }
      }

      messages.value.push({
        id: crypto.randomUUID(),
        role: "assistant",
        roleLabel: "AI 助手",
        content: mockReply(content),
      });
      chatStatus.value = "演示模式";
      chatLoading.value = false;
      await nextTick();
      chatWindow.value.scrollTop = chatWindow.value.scrollHeight;
    };

    const _sendAgentMessage = async (content) => {
      try {
        const url = `${apiBase.value.replace(/\/$/, "")}/agent/chat`;
        const body = {
          messages: messages.value.map((msg) => ({ role: msg.role, content: msg.content })),
          model: model.value || undefined,
          session_id: agentSessionId.value || undefined,
        };
        const resp = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        if (!resp.ok) throw new Error("agent_failed");
        const data = await resp.json();

        agentSessionId.value = data.session_id || "";

        const msgId = crypto.randomUUID();
        if (data.status === "completed") {
          messages.value.push({
            id: msgId,
            role: "assistant",
            roleLabel: "AI Agent",
            content: data.reply || "我已完成处理，但没有更多可展示的结论。",
            agentEvents: data.events || [],
          });
          chatStatus.value = "完成";
        } else if (data.status === "needs_approval") {
          messages.value.push({
            id: msgId,
            role: "assistant",
            roleLabel: "AI Agent",
            content: data.reply || "我已经完成分析，接下来需要你的确认才能继续。",
            agentEvents: data.events || [],
            pendingApproval: data.approval || null,
          });
          chatStatus.value = "等待审批";
        }
      } catch (error) {
        messages.value.push({
          id: crypto.randomUUID(),
          role: "assistant",
          roleLabel: "AI Agent",
          content: `Agent 请求失败：${error.message}`,
        });
        chatStatus.value = "执行失败";
      }
      chatLoading.value = false;
      await nextTick();
      if (chatWindow.value) chatWindow.value.scrollTop = chatWindow.value.scrollHeight;
    };

    const _streamRagMessage = async () => {
      const base = apiBase.value.replace(/\/$/, "");
      const payload = {
        model: model.value || undefined,
        messages: messages.value.map((msg) => ({ role: msg.role, content: msg.content })),
        searchContext: searchResults.value.slice(0, 5),
      };

      const resp = await fetch(`${base}/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!resp.ok || !resp.body) throw new Error("stream_failed");

      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      let finalText = "";
      const assistantMsg = {
        id: crypto.randomUUID(),
        role: "assistant",
        roleLabel: "AI 助手",
        content: "",
      };
      messages.value.push(assistantMsg);

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";

        for (const chunk of chunks) {
          const lines = chunk.split("\n");
          let event = "message";
          let dataLine = "";
          for (const line of lines) {
            if (line.startsWith("event: ")) event = line.slice(7).trim();
            if (line.startsWith("data: ")) dataLine += line.slice(6);
          }
          if (!dataLine) continue;
          const data = JSON.parse(dataLine);

          if (event === "delta") {
            finalText += data.text || "";
            assistantMsg.content = finalText;
            await nextTick();
            if (chatWindow.value) chatWindow.value.scrollTop = chatWindow.value.scrollHeight;
          } else if (event === "done") {
            assistantMsg.content = data.reply || finalText;
            finalText = assistantMsg.content;
          } else if (event === "error") {
            throw new Error(data.message || "stream_error");
          }
        }
      }

      chatStatus.value = "完成";
      chatLoading.value = false;
      await nextTick();
      if (chatWindow.value) chatWindow.value.scrollTop = chatWindow.value.scrollHeight;
    };

    const approveAction = async (message, approved) => {
      if (!message.pendingApproval) return;
      const { action_id } = message.pendingApproval;
      message.pendingApproval = null;
      chatLoading.value = true;
      chatStatus.value = approved ? "执行中..." : "取消中...";
      try {
        const url = `${apiBase.value.replace(/\/$/, "")}/agent/approve`;
        const resp = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: agentSessionId.value,
            action_id,
            approved,
          }),
        });
        if (!resp.ok) throw new Error("approve_failed");
        const data = await resp.json();
        const msgId = crypto.randomUUID();
        if (data.status === "completed") {
          messages.value.push({
            id: msgId,
            role: "assistant",
            roleLabel: "AI Agent",
            content: data.reply || "操作已完成。",
            agentEvents: data.events || [],
          });
          chatStatus.value = "完成";
        } else if (data.status === "needs_approval") {
          messages.value.push({
            id: msgId,
            role: "assistant",
            roleLabel: "AI Agent",
            content: data.reply || "还需要进一步确认。",
            agentEvents: data.events || [],
            pendingApproval: data.approval || null,
          });
          chatStatus.value = "等待审批";
        } else if (data.status === "cancelled") {
          messages.value.push({
            id: msgId,
            role: "assistant",
            roleLabel: "AI Agent",
            content: "操作已取消。",
            agentEvents: data.events || [],
          });
          chatStatus.value = "已取消";
        }
      } catch (error) {
        chatStatus.value = "审批请求失败";
      }
      chatLoading.value = false;
      await nextTick();
      if (chatWindow.value) chatWindow.value.scrollTop = chatWindow.value.scrollHeight;
    };

    onMounted(() => {
      loadIndex();
      loadProjects();
    });

    return {
      searchInput,
      chatInput,
      chatWindow,
      settingsOpen,
      apiBase,
      chatEndpoint,
      searchEndpoint,
      provider,
      model,
      useRemoteSearch,
      knowledgeItems,
      indexUpdated,
      activeTab,
      searchQuery,
      searchResults,
      searchStatus,
      searchChips,
      projects,
      activeProjectId,
      activeProjectName,
      selectedProjectId,
      projectModalOpen,
      projectForm,
      projectStatus,
      messages,
      chatDraft,
      chatLoading,
      chatStatus,
      chatMode,
      setChatMode,
      agentSessionId,
      approveAction,
      providerLabel,
      toggleSettings,
      saveSettings,
      resetSession,
      focusSearch,
      focusChat,
      switchTab,
      applyChip,
      copyPath,
      loadProjects,
      openProjectModal,
      closeProjectModal,
      newProject,
      testProjectConnection,
      saveProject,
      activateProject,
      deleteProject,
      performSearch,
      sendMessage,
      generateDoc,
      renderMarkdown: (text) => marked.parse(text),
    };
  },
}).mount("#app");

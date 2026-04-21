<template>
  <div class="page page--with-overlay">
    <div class="page-header">
      <h2>模型验证与策略调优</h2>
      <p>这里用于决定系统默认模型、推荐阈值和特征方案，而不是替代正式检测入口。</p>
    </div>

    <div v-if="evaluating" class="page-loading-mask">
      <div class="page-loading-mask__card">
        <div class="page-loading-mask__title">正在执行实验评估</div>
        <div class="page-loading-mask__text">系统正在上传流量并进行阈值扫描，请稍候，不建议此时切换页面。</div>
      </div>
    </div>

    <div v-if="loadingLookups" class="empty-state">正在加载评估配置与策略建议，请稍候...</div>

    <TaskReportHeader
      :title="'当前系统默认策略建议'"
      :summary="strategySummary"
      :conclusion="strategyConclusion"
      tone="neutral"
    />

    <ConclusionCards :cards="strategyCards" />

    <div class="content-grid">
      <SectionPanel title="验证配置" description="支持样例校准与上传流量观察，结果用于指导正式检测策略。">
        <el-form label-position="top" class="form-grid">
          <el-form-item label="数据来源">
            <el-radio-group v-model="form.inputMode">
              <el-radio-button label="sample">内置样例</el-radio-button>
              <el-radio-button label="upload">上传文件</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="评估模型">
            <el-select v-model="form.modelKey" placeholder="请选择模型">
              <el-option v-for="item in availableModels" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </el-form-item>

          <el-form-item label="特征方案">
            <el-select v-model="form.featureScheme">
              <el-option v-for="item in featureSchemes" :key="item.key" :label="item.name" :value="item.key" />
            </el-select>
            <div class="inline-help">{{ currentFeatureSchemeHelp }}</div>
          </el-form-item>

          <el-form-item v-if="form.inputMode === 'sample'" label="验证样例">
            <el-select v-model="form.sampleKey" placeholder="请选择样例">
              <el-option
                v-for="item in samples"
                :key="item.key"
                :label="`${item.name}（${item.filename}）`"
                :value="item.key"
              />
            </el-select>
            <div v-if="currentSample" class="inline-help">{{ currentSample.description }}</div>
          </el-form-item>

          <el-form-item label="阈值起点">
            <el-slider v-model="form.thresholdStart" :step="0.01" :min="0.05" :max="0.9" show-input />
          </el-form-item>

          <el-form-item label="阈值终点">
            <el-slider v-model="form.thresholdEnd" :step="0.01" :min="0.1" :max="0.99" show-input />
          </el-form-item>

          <el-form-item label="扫描步数">
            <el-slider v-model="form.steps" :step="1" :min="3" :max="15" show-input />
          </el-form-item>

          <el-form-item label="高危阈值">
            <el-slider v-model="form.highRiskThreshold" :step="0.01" :min="0.5" :max="0.99" show-input />
          </el-form-item>

          <el-form-item v-if="form.inputMode === 'upload'" label="流量文件">
            <el-upload
              drag
              :auto-upload="false"
              :show-file-list="true"
              :limit="1"
              :on-change="handleFileChange"
              :before-upload="preventAutoUpload"
            >
              <div class="upload-copy">拖拽文件到此处，或点击选择 CSV/TXT 文件</div>
            </el-upload>
          </el-form-item>

          <el-form-item>
            <div class="action-row">
              <el-button type="primary" :loading="evaluating" @click="runEvaluation">开始验证</el-button>
              <el-button plain @click="refreshLookups">刷新配置</el-button>
              <el-button plain @click="openDetectWithDefaultStrategy">按默认策略去检测</el-button>
            </div>
          </el-form-item>
        </el-form>
      </SectionPanel>

      <SectionPanel title="当前策略建议" description="这块先给结论，再说明为什么。">
        <div v-if="strategyLoading && !strategyRecommendation" class="inline-help">策略建议正在补充加载，先展示基础评估配置。</div>
        <div class="evaluation-recommend evaluation-recommend--accent">
          <div class="evaluation-recommend__header">
            <div>
              <div class="evaluation-recommend__eyebrow">Default Strategy</div>
              <div class="evaluation-recommend__title">{{ recommendedDeploymentLabel }}</div>
              <div class="evaluation-recommend__description">{{ deploymentSummary }}</div>
            </div>
            <div class="evaluation-recommend__badge">部署推荐</div>
          </div>
          <ul class="evaluation-recommend__list">
            <li v-for="item in deploymentItems" :key="item.title" class="evaluation-recommend__item">
              <div class="evaluation-recommend__item-title">{{ item.title }}</div>
              <div class="evaluation-recommend__item-text">{{ item.text }}</div>
            </li>
          </ul>
          <div class="evaluation-recommend__footer">
            <span>默认模型：{{ recommendedDeploymentLabel }}</span>
            <span>推荐特征：{{ featureSchemeRecommendation.name }}</span>
            <span>当前关注：{{ scenarioGuide.badge }}</span>
          </div>
        </div>
      </SectionPanel>
    </div>

    <div class="analysis-tabs evaluation-lab-tabs">
      <el-tabs v-model="activeLabTab" stretch>
        <el-tab-pane label="特征实验" name="feature" lazy />
        <el-tab-pane label="模型实验" name="model" lazy />
        <el-tab-pane label="阈值验证" name="threshold" lazy />
      </el-tabs>
    </div>

    <div v-show="activeLabTab === 'feature'" class="content-grid">
      <SectionPanel title="候选方案工坊" description="在实验室里直接创建新的特征方案，再自动纳入当前特征实验与模型实验。">
        <el-form label-position="top" class="form-grid">
          <el-form-item label="实验任务">
            <el-radio-group v-model="schemeBuilderForm.taskType">
              <el-radio-button label="binary">Botnet 检测</el-radio-button>
              <el-radio-button label="behavior">行为细分</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="生成方式">
            <el-radio-group v-model="schemeBuilderForm.creationMode">
              <el-radio-button label="correlation_topk">相关性 TopK</el-radio-button>
              <el-radio-button label="importance_topk">重要性 TopK</el-radio-button>
              <el-radio-button label="custom_manual">手工勾选</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="方案名称">
            <el-input v-model="schemeBuilderForm.schemeName" placeholder="例如：Top15 行为候选" />
          </el-form-item>

          <el-form-item label="备注说明">
            <el-input
              v-model="schemeBuilderForm.description"
              type="textarea"
              :rows="2"
              placeholder="说明这套方案想验证什么，比如更轻量、偏行为区分、人工业务理解等。"
            />
          </el-form-item>

          <el-form-item v-if="schemeBuilderForm.creationMode !== 'custom_manual'" label="TopK 规模">
            <el-slider v-model="schemeBuilderForm.topK" :step="1" :min="3" :max="57" show-input />
          </el-form-item>

          <el-form-item v-else label="手工特征列表">
            <el-select
              v-model="schemeBuilderForm.features"
              multiple
              collapse-tags
              collapse-tags-tooltip
              filterable
              placeholder="请选择至少 3 个特征"
            >
              <el-option v-for="item in featureCatalogOptions" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>

          <el-form-item>
            <div class="action-row">
              <el-button type="primary" :loading="schemeMutationLoading" @click="createLabScheme">创建并评估方案</el-button>
              <el-button plain :loading="schemeListLoading" @click="loadFeatureLabSchemes">刷新候选方案</el-button>
            </div>
            <div class="inline-help">{{ schemeBuilderHint }}</div>
          </el-form-item>
        </el-form>
      </SectionPanel>

      <SectionPanel title="已保存候选方案" description="这里只展示你后来新增的实验候选，不和系统内置方案混在一起。">
        <div v-if="schemeListLoading && labSchemes.length === 0" class="empty-state">正在加载候选方案...</div>
        <div v-else-if="labSchemes.length === 0" class="empty-state">当前还没有自定义候选方案，先从左侧工坊创建一套吧。</div>
        <div v-else class="lab-scheme-board">
          <div v-for="item in labSchemes" :key="item.key" class="lab-scheme-card">
            <div class="lab-scheme-card__header">
              <div>
                <div class="lab-scheme-card__title">{{ item.name }}</div>
                <div class="lab-scheme-card__meta">
                  <span>{{ item.task_type === "behavior" ? "行为细分" : "Botnet 检测" }}</span>
                  <span>{{ creationModeLabel(item.creation_mode) }}</span>
                  <span>{{ item.feature_count }} 维</span>
                </div>
              </div>
              <el-button
                link
                type="danger"
                :loading="deletingSchemeKey === item.key"
                @click="removeLabScheme(item)"
              >
                删除
              </el-button>
            </div>
            <div class="lab-scheme-card__description">{{ item.description || "当前没有补充说明。" }}</div>
            <div class="feature-pill-list">
              <span v-for="feature in item.features.slice(0, 6)" :key="`${item.key}-${feature}`" class="feature-pill">
                {{ feature }}
              </span>
            </div>
          </div>
        </div>
      </SectionPanel>
    </div>

    <div v-show="activeLabTab === 'feature'" class="evaluation-recommend-grid">
      <SectionPanel title="特征筛选实验总览" description="先说明为什么选这套特征，再谈不同模型在这套特征上的表现。">
        <div v-if="featureLabLoading && !featureLabSnapshot" class="inline-help">特征筛选实验正在准备，请稍候...</div>
        <div v-else-if="recommendedFeatureSchemeSummary" class="evaluation-recommend evaluation-recommend--accent">
          <div class="evaluation-recommend__header">
            <div>
              <div class="evaluation-recommend__eyebrow">Feature Selection Lab</div>
              <div class="evaluation-recommend__title">{{ featureLabSnapshot?.recommendation.recommended_scheme_name }}</div>
              <div class="evaluation-recommend__description">{{ featureLabSnapshot?.recommendation.summary }}</div>
            </div>
            <div class="evaluation-recommend__badge">特征推荐</div>
          </div>
          <ul class="evaluation-recommend__list">
            <li v-for="(item, index) in recommendedFeatureSchemeSummary.selection_reason" :key="`${recommendedFeatureSchemeSummary.key}-${index}`" class="evaluation-recommend__item">
              <div class="evaluation-recommend__item-title">选择依据 {{ index + 1 }}</div>
              <div class="evaluation-recommend__item-text">{{ item }}</div>
            </li>
          </ul>
          <div class="feature-pill-list">
            <span v-for="item in recommendedFeatureSchemeSummary.representative_features" :key="item" class="feature-pill">
              {{ item }}
            </span>
          </div>
          <div class="evaluation-recommend__footer">
            <span>样本总数：{{ featureLabSnapshot?.dataset_summary.total_samples ?? "--" }}</span>
            <span>推荐方案 F1：{{ recommendedFeatureSchemeSummary.best_f1_score ? percentLabel(recommendedFeatureSchemeSummary.best_f1_score) : "--" }}</span>
            <span>最佳模型：{{ recommendedFeatureSchemeSummary.best_model }}</span>
          </div>
        </div>
        <div v-else class="inline-help">特征实验数据暂未加载完成，当前先展示基础评估结果。</div>
      </SectionPanel>

      <SectionPanel title="Top10 相关性热力图" description="展示自动筛出的前10个高相关特征之间的关系，方便判断冗余与组合价值。">
        <HeatmapChart
          v-if="featureHeatmap.xLabels.length > 0"
          :x-labels="featureHeatmap.xLabels"
          :y-labels="featureHeatmap.yLabels"
          :values="featureHeatmap.values"
        />
        <div v-else class="empty-state">特征热力图暂未生成。</div>
      </SectionPanel>
    </div>

    <ConclusionCards v-show="activeLabTab === 'feature'" :cards="featureLabSummaryCards" />

    <div v-show="activeLabTab === 'feature'" class="content-grid">
      <SectionPanel title="特征与标签相关性 Top10" description="先看哪些特征和标签关系最强，再决定是否压缩成更轻量的方案。">
        <SimpleBarChart v-if="labelCorrelationTop10.length > 0" :data="labelCorrelationTop10" />
        <div v-else class="empty-state">标签相关性数据暂未生成。</div>
      </SectionPanel>

      <SectionPanel title="推荐方案关键特征重要性" description="用随机森林重要性补充验证推荐方案中的核心特征是否真正贡献判定效果。">
        <SimpleBarChart v-if="recommendedSchemeImportanceTop10.length > 0" :data="recommendedSchemeImportanceTop10" />
        <div v-else class="empty-state">推荐方案的重要性排序暂未生成。</div>
      </SectionPanel>
    </div>

    <div v-show="activeLabTab === 'feature'" class="evaluation-compare-grid">
      <SectionPanel title="特征方案对比" description="把轻量候选、默认方案和57维基线放在同一张表里看，方便后续继续扩展新方案。">
        <div class="evaluation-compare evaluation-compare--accent">
          <div class="evaluation-compare__header">
            <div>
              <div class="evaluation-compare__eyebrow">Scheme Comparison</div>
              <div class="evaluation-compare__title">当前特征实验对比结论</div>
              <div class="evaluation-compare__description">这里保留方案规模、最佳模型、最佳 F1 和选择理由，方便你后面继续补新的特征方案实验。</div>
            </div>
            <div class="evaluation-compare__badge">可持续扩展</div>
          </div>
          <div class="evaluation-compare__table">
            <div class="evaluation-compare__row evaluation-compare__row--head">
              <div>方案</div>
              <div>最佳模型</div>
              <div>结论</div>
            </div>
            <div v-for="item in featureLabSchemeRows" :key="item.name" class="evaluation-compare__row">
              <div class="evaluation-compare__metric">{{ item.name }}</div>
              <div class="evaluation-compare__value" :class="item.valueTone">
                <strong>{{ item.bestModel }}</strong>
                <div>{{ item.meta }}</div>
              </div>
              <div class="evaluation-compare__value">
                <strong>{{ item.recommendation }}</strong>
                <div>{{ item.reason }}</div>
              </div>
            </div>
          </div>
        </div>
      </SectionPanel>

      <SectionPanel title="冗余特征提示" description="高度相关的特征不一定都要保留，这里给出当前热力图下最值得关注的冗余对。">
        <div class="evaluation-tip evaluation-tip--info">
          <div class="evaluation-tip__header">
            <div>
              <div class="evaluation-tip__eyebrow">Redundancy Watch</div>
              <div class="evaluation-tip__title">优先关注这些特征对是否重复表达</div>
              <div class="evaluation-tip__description">后续如果你要继续做 Top15、Top12 或新的自定义方案，可以先从这些高冗余特征对入手裁剪。</div>
            </div>
            <div class="evaluation-tip__badge">冗余提示</div>
          </div>
          <ul class="evaluation-tip__list">
            <li v-for="item in redundancyInsights" :key="`${item.left}-${item.right}`" class="evaluation-tip__item">
              <div class="evaluation-tip__item-title">{{ item.left }} × {{ item.right }}</div>
              <div class="evaluation-tip__item-text">绝对相关性 {{ item.correlation.toFixed(2) }}，继续压缩特征方案时可优先检查这组是否需要同时保留。</div>
            </li>
          </ul>
          <div class="evaluation-tip__footer">
            <span>热力图来源：自动 Top10</span>
            <span>当前 Top20 重合：{{ featureLabSnapshot?.dataset_summary.current_top20_overlap ?? "--" }}/20</span>
            <span>完整候选池：{{ featureLabSnapshot?.dataset_summary.feature_count ?? "--" }} 维</span>
          </div>
        </div>
      </SectionPanel>
    </div>

    <div v-show="activeLabTab === 'model'" class="content-grid">
      <SectionPanel title="模型对比实验" description="固定某一套特征方案后，再比较不同模型的 Accuracy、Precision、Recall 和 F1。">
        <div class="action-row">
          <el-radio-group v-model="labFocusScheme" size="small">
            <el-radio-button v-for="item in labSchemeOptions" :key="item.key" :label="item.key">
              {{ item.name }}
            </el-radio-button>
          </el-radio-group>
        </div>
        <GroupedBarChart v-if="labBenchmarkCategories.length > 0" :categories="labBenchmarkCategories" :series="labBenchmarkSeries" />
        <div v-else class="empty-state">当前特征方案还没有模型实验结果。</div>
      </SectionPanel>

      <SectionPanel title="当前特征方案下的模型结论" description="这一块直接回答：在同一套特征下，哪个模型最值得保留为正式候选。">
        <div v-if="activeLabSchemeSummary" class="evaluation-compare evaluation-compare--accent">
          <div class="evaluation-compare__header">
            <div>
              <div class="evaluation-compare__eyebrow">Model Benchmark</div>
              <div class="evaluation-compare__title">{{ activeLabSchemeSummary.name }}</div>
              <div class="evaluation-compare__description">
                当前查看 {{ activeLabSchemeSummary.feature_count }} 维方案，最佳模型为 {{ activeLabBestBenchmark?.model_name ?? activeLabSchemeSummary.best_model }}。
              </div>
            </div>
            <div class="evaluation-compare__badge">固定特征看模型</div>
          </div>
          <div class="evaluation-compare__table">
            <div class="evaluation-compare__row evaluation-compare__row--head">
              <div>模型</div>
              <div>核心指标</div>
              <div>结论</div>
            </div>
            <div v-for="item in labBenchmarkRows" :key="`${activeLabSchemeSummary.key}-${item.modelName}`" class="evaluation-compare__row">
              <div class="evaluation-compare__metric">{{ item.modelName }}</div>
              <div class="evaluation-compare__value" :class="item.valueTone">
                <strong>{{ item.f1 }}</strong>
                <div>{{ item.meta }}</div>
              </div>
              <div class="evaluation-compare__value">
                <strong>{{ item.recommendation }}</strong>
                <div>{{ item.reason }}</div>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="empty-state">当前还没有可用的模型实验结论。</div>
      </SectionPanel>
    </div>

    <div v-show="activeLabTab === 'feature'" class="evaluation-recommend-grid">
      <SectionPanel title="细粒度行为特征实验" description="二级细分模型不能直接沿用一级检测结论，这里单独展示行为细分任务的特征选择依据。">
        <div v-if="featureLabLoading && !behaviorFeatureLab" class="inline-help">行为细分特征实验正在准备，请稍候...</div>
        <div v-else-if="behaviorRecommendedFeatureSchemeSummary" class="evaluation-recommend evaluation-recommend--accent">
          <div class="evaluation-recommend__header">
            <div>
              <div class="evaluation-recommend__eyebrow">Behavior Feature Lab</div>
              <div class="evaluation-recommend__title">{{ behaviorFeatureLab?.recommendation.recommended_scheme_name }}</div>
              <div class="evaluation-recommend__description">{{ behaviorFeatureLab?.recommendation.summary }}</div>
            </div>
            <div class="evaluation-recommend__badge">细分特征</div>
          </div>
          <ul class="evaluation-recommend__list">
            <li v-for="(item, index) in behaviorRecommendedFeatureSchemeSummary.selection_reason" :key="`${behaviorRecommendedFeatureSchemeSummary.key}-${index}`" class="evaluation-recommend__item">
              <div class="evaluation-recommend__item-title">细分依据 {{ index + 1 }}</div>
              <div class="evaluation-recommend__item-text">{{ item }}</div>
            </li>
          </ul>
          <div class="feature-pill-list">
            <span v-for="item in behaviorRecommendedFeatureSchemeSummary.representative_features" :key="`behavior-${item}`" class="feature-pill">
              {{ item }}
            </span>
          </div>
          <div class="evaluation-recommend__footer">
            <span>标签来源：{{ labelSourceLabel(behaviorFeatureLab?.dataset_summary.label_source) }}</span>
            <span>标签类别：{{ behaviorFeatureLab?.dataset_summary.label_count ?? "--" }}</span>
            <span>推荐 Macro-F1：{{ behaviorRecommendedFeatureSchemeSummary.best_f1_score ? percentLabel(behaviorRecommendedFeatureSchemeSummary.best_f1_score) : "--" }}</span>
          </div>
        </div>
        <div v-else class="inline-help">行为细分特征实验暂未加载完成。</div>
      </SectionPanel>

      <SectionPanel title="细分任务 Top10 热力图" description="展示行为细分任务下最相关特征之间的关联强度，避免把一级检测的热力图误当成二级细分依据。">
        <HeatmapChart
          v-if="behaviorFeatureHeatmap.xLabels.length > 0"
          :x-labels="behaviorFeatureHeatmap.xLabels"
          :y-labels="behaviorFeatureHeatmap.yLabels"
          :values="behaviorFeatureHeatmap.values"
        />
        <div v-else class="empty-state">细分热力图暂未生成。</div>
      </SectionPanel>
    </div>

    <ConclusionCards v-show="activeLabTab === 'feature'" :cards="behaviorFeatureLabSummaryCards" />

    <div v-show="activeLabTab === 'feature'" class="content-grid">
      <SectionPanel title="细分标签相关性 Top10" description="这里看的不是 Botnet/Normal，而是行为细分类别对特征的区分贡献。">
        <SimpleBarChart v-if="behaviorLabelCorrelationTop10.length > 0" :data="behaviorLabelCorrelationTop10" />
        <div v-else class="empty-state">细分标签相关性数据暂未生成。</div>
      </SectionPanel>

      <SectionPanel title="细分推荐方案关键特征重要性" description="用细分任务自己的模型重要性，验证这套特征是否真的有助于区分不同攻击行为。">
        <SimpleBarChart v-if="behaviorRecommendedSchemeImportanceTop10.length > 0" :data="behaviorRecommendedSchemeImportanceTop10" />
        <div v-else class="empty-state">细分推荐方案的重要性排序暂未生成。</div>
      </SectionPanel>
    </div>

    <div v-show="activeLabTab === 'model'" class="content-grid">
      <SectionPanel title="细分模型对比实验" description="固定某一套细分特征方案后，再比较不同模型在行为细分任务上的表现。">
        <div class="action-row">
          <el-radio-group v-model="behaviorLabFocusScheme" size="small">
            <el-radio-button v-for="item in behaviorLabSchemeOptions" :key="`behavior-${item.key}`" :label="item.key">
              {{ item.name }}
            </el-radio-button>
          </el-radio-group>
        </div>
        <GroupedBarChart v-if="behaviorLabBenchmarkCategories.length > 0" :categories="behaviorLabBenchmarkCategories" :series="behaviorLabBenchmarkSeries" />
        <div v-else class="empty-state">当前细分特征方案还没有模型实验结果。</div>
      </SectionPanel>

      <SectionPanel title="细分特征方案对比" description="把 Top10、Top20 和 57维 在二级行为细分任务上的效果放在同一张表里看。">
        <div v-if="activeBehaviorLabSchemeSummary" class="evaluation-compare evaluation-compare--accent">
          <div class="evaluation-compare__header">
            <div>
              <div class="evaluation-compare__eyebrow">Behavior Scheme Comparison</div>
              <div class="evaluation-compare__title">当前行为细分实验结论</div>
              <div class="evaluation-compare__description">
                当前查看 {{ activeBehaviorLabSchemeSummary.feature_count }} 维细分方案，最佳模型为 {{ activeBehaviorLabBestBenchmark?.model_name ?? activeBehaviorLabSchemeSummary.best_model }}。
              </div>
            </div>
            <div class="evaluation-compare__badge">二级细分</div>
          </div>
          <div class="evaluation-compare__table">
            <div class="evaluation-compare__row evaluation-compare__row--head">
              <div>方案/模型</div>
              <div>核心指标</div>
              <div>结论</div>
            </div>
            <div v-for="item in behaviorFeatureLabSchemeRows" :key="item.name" class="evaluation-compare__row">
              <div class="evaluation-compare__metric">{{ item.name }}</div>
              <div class="evaluation-compare__value" :class="item.valueTone">
                <strong>{{ item.bestModel }}</strong>
                <div>{{ item.meta }}</div>
              </div>
              <div class="evaluation-compare__value">
                <strong>{{ item.recommendation }}</strong>
                <div>{{ item.reason }}</div>
              </div>
            </div>
            <div v-for="item in behaviorLabBenchmarkRows" :key="`${activeBehaviorLabSchemeSummary.key}-${item.modelName}`" class="evaluation-compare__row">
              <div class="evaluation-compare__metric">{{ item.modelName }}</div>
              <div class="evaluation-compare__value" :class="item.valueTone">
                <strong>{{ item.f1 }}</strong>
                <div>{{ item.meta }}</div>
              </div>
              <div class="evaluation-compare__value">
                <strong>{{ item.recommendation }}</strong>
                <div>{{ item.reason }}</div>
              </div>
            </div>
          </div>
          <div class="evaluation-recommend__footer">
            <span>细分标签来源：{{ labelSourceLabel(behaviorFeatureLab?.dataset_summary.label_source) }}</span>
            <span>Top20 重合：{{ behaviorFeatureLab?.dataset_summary.current_top20_overlap ?? "--" }}/20</span>
            <span>候选类别：{{ behaviorFeatureLab?.dataset_summary.label_count ?? "--" }}</span>
          </div>
        </div>
        <div v-else class="empty-state">当前还没有可用的细分实验结论。</div>
      </SectionPanel>
    </div>

    <div v-show="activeLabTab === 'model'" class="content-grid">
      <SectionPanel title="模型能力对比" description="采用百分制展示 Accuracy、Precision、Recall、F1，方便做部署取舍。">
        <GroupedBarChart :categories="benchmarkCategories" :series="benchmarkSeries" />
      </SectionPanel>

      <SectionPanel title="部署推荐 vs 精度上限" description="左边偏向正式部署，右边保留为离线精度参考。">
        <RadarChart :indicators="['Accuracy', 'Precision', 'Recall', 'F1']" :series="strategyRadarSeries" />
      </SectionPanel>
    </div>

    <div v-show="activeLabTab === 'feature'" class="evaluation-compare-grid">
      <SectionPanel title="特征方案建议" description="看性能提升是否值得付出更多特征复杂度。">
        <div class="evaluation-compare evaluation-compare--accent">
          <div class="evaluation-compare__header">
            <div>
              <div class="evaluation-compare__eyebrow">Feature Scheme</div>
              <div class="evaluation-compare__title">{{ featureSchemeRecommendation.title }}</div>
              <div class="evaluation-compare__description">{{ featureSchemeRecommendation.summary }}</div>
            </div>
            <div class="evaluation-compare__badge">{{ featureSchemeRecommendation.badge }}</div>
          </div>
          <div class="evaluation-compare__table">
            <div class="evaluation-compare__row evaluation-compare__row--head">
              <div>方案</div>
              <div>最佳模型</div>
              <div>结论</div>
            </div>
            <div v-for="item in featureSchemeRows" :key="item.name" class="evaluation-compare__row">
              <div class="evaluation-compare__metric">{{ item.name }}</div>
              <div class="evaluation-compare__value" :class="item.valueTone">
                <strong>{{ item.bestModel }}</strong>
                <div>{{ item.meta }}</div>
              </div>
              <div class="evaluation-compare__value">
                <strong>{{ item.recommendation }}</strong>
                <div>{{ item.reason }}</div>
              </div>
            </div>
          </div>
        </div>
      </SectionPanel>

    </div>

    <div v-show="activeLabTab === 'threshold'" class="evaluation-compare-grid">
      <SectionPanel title="验证场景提示" description="不同样例承担的验证任务不同，关注点也应该不同。">
        <div class="evaluation-tip" :class="`evaluation-tip--${scenarioGuide.tone}`">
          <div class="evaluation-tip__header">
            <div>
              <div class="evaluation-tip__eyebrow">Validation Focus</div>
              <div class="evaluation-tip__title">{{ scenarioGuide.title }}</div>
              <div class="evaluation-tip__description">{{ scenarioGuide.summary }}</div>
            </div>
            <div class="evaluation-tip__badge">{{ scenarioGuide.badge }}</div>
          </div>
          <ul class="evaluation-tip__list">
            <li v-for="item in scenarioGuide.items" :key="item.title" class="evaluation-tip__item">
              <div class="evaluation-tip__item-title">{{ item.title }}</div>
              <div class="evaluation-tip__item-text">{{ item.text }}</div>
            </li>
          </ul>
          <div class="evaluation-tip__footer">
            <span v-for="item in scenarioGuide.meta" :key="item">{{ item }}</span>
          </div>
        </div>
      </SectionPanel>
    </div>

    <template v-if="evaluationResult">
      <TaskReportHeader
        :title="`${evaluationResult.model_name} · ${evaluationResult.filename}`"
        :summary="evaluationSummary"
        :conclusion="thresholdAdvice.title"
        :tone="evaluationTone"
      />

      <ConclusionCards :cards="evaluationCards" />

      <div class="action-row">
        <el-button type="primary" @click="openDetectWithScanStrategy">按本次建议去检测</el-button>
        <el-button plain @click="downloadEvaluationCsv">导出阈值扫描结果</el-button>
      </div>

      <div class="analysis-tabs">
        <el-tabs v-model="activeResultTab">
          <el-tab-pane label="结论总览" name="summary" lazy>
            <div class="evaluation-recommend-grid">
              <SectionPanel
                :title="metricSeries.length > 0 ? '阈值 vs Precision / Recall / F1' : '当前验证说明'"
                :description="metricSeries.length > 0 ? '标签已知时，这里最能反映阈值调整的收益和代价。' : '上传未知标签流量时，系统只能给观察性建议。'"
              >
                <MultiLineChart v-if="metricSeries.length > 0" :labels="thresholdLabels" :series="metricSeries" />
                <div v-else class="evaluation-tip evaluation-tip--info">
                  <div class="evaluation-tip__header">
                    <div>
                      <div class="evaluation-tip__eyebrow">Observation Only</div>
                      <div class="evaluation-tip__title">当前上传模式没有真实标签</div>
                      <div class="evaluation-tip__description">因此这里不会展示 Precision / Recall / F1，而是根据攻击占比变化趋势给出观察性阈值建议。</div>
                    </div>
                    <div class="evaluation-tip__badge">无标签</div>
                  </div>
                </div>
              </SectionPanel>

              <SectionPanel title="本次阈值建议" description="这一块给你的是可执行建议，而不是单纯把图摆出来。">
                <div class="evaluation-recommend evaluation-recommend--accent">
                  <div class="evaluation-recommend__header">
                    <div>
                      <div class="evaluation-recommend__eyebrow">Threshold Advice</div>
                      <div class="evaluation-recommend__title">{{ thresholdAdvice.title }}</div>
                      <div class="evaluation-recommend__description">{{ thresholdAdvice.summary }}</div>
                    </div>
                    <div class="evaluation-recommend__badge">{{ thresholdAdvice.badge }}</div>
                  </div>
                  <ul class="evaluation-recommend__list">
                    <li v-for="item in thresholdAdvice.items" :key="item.title" class="evaluation-recommend__item">
                      <div class="evaluation-recommend__item-title">{{ item.title }}</div>
                      <div class="evaluation-recommend__item-text">{{ item.text }}</div>
                    </li>
                  </ul>
                  <div class="evaluation-recommend__footer">
                    <span>推荐阈值：{{ thresholdAdvice.thresholdLabel }}</span>
                    <span>高危阈值：{{ thresholdAdvice.highRiskLabel }}</span>
                    <span>扫描点数：{{ evaluationResult.threshold_points.length }}</span>
                  </div>
                </div>
              </SectionPanel>
            </div>

            <SectionPanel title="当前实验观察" description="把本次扫描里值得带走的结论直接写出来。">
              <div class="evaluation-tip" :class="`evaluation-tip--${evaluationTipTone}`">
                <div class="evaluation-tip__header">
                  <div>
                    <div class="evaluation-tip__eyebrow">Takeaways</div>
                    <div class="evaluation-tip__title">{{ evaluationObservationTitle }}</div>
                    <div class="evaluation-tip__description">{{ evaluationObservationSummary }}</div>
                  </div>
                  <div class="evaluation-tip__badge">实验结论</div>
                </div>
                <ul class="evaluation-tip__list">
                  <li v-for="item in evaluationObservations" :key="item.title" class="evaluation-tip__item">
                    <div class="evaluation-tip__item-title">{{ item.title }}</div>
                    <div class="evaluation-tip__item-text">{{ item.text }}</div>
                  </li>
                </ul>
                <div class="evaluation-tip__footer">
                  <span>{{ evaluationResult.model_name }}</span>
                  <span>{{ featureSchemeLabel(evaluationResult.feature_scheme) }}</span>
                  <span>{{ evaluationResult.filename }}</span>
                </div>
              </div>
            </SectionPanel>
          </el-tab-pane>

          <el-tab-pane label="阈值趋势" name="trend" lazy>
            <div class="content-grid">
              <SectionPanel title="阈值 vs 攻击占比" description="看攻击占比变化，判断阈值升高后系统会变得多保守。">
                <LineChart :points="attackRatePoints" color="#d88922" />
              </SectionPanel>

              <SectionPanel title="阈值 vs 高风险流量数" description="看高危流量筛选是否过严或过松。">
                <LineChart :points="highRiskPoints" color="#d25565" />
              </SectionPanel>
            </div>
          </el-tab-pane>

          <el-tab-pane label="阈值明细" name="detail" lazy>
            <SectionPanel title="阈值明细表" description="便于你回看每个阈值点，不需要再去 notebook 里翻。">
              <div class="history-table-shell">
                <el-table class="history-table" :data="evaluationResult.threshold_points" stripe max-height="560">
                  <el-table-column prop="threshold" label="阈值" width="90" />
                  <el-table-column prop="attack_rate" label="攻击占比" width="100" />
                  <el-table-column prop="high_risk_count" label="高风险数" width="100" />
                  <el-table-column prop="accuracy" label="Accuracy" width="100" />
                  <el-table-column prop="precision" label="Precision" width="100" />
                  <el-table-column prop="recall" label="Recall" width="100" />
                  <el-table-column prop="f1_score" label="F1" width="90" />
                </el-table>
              </div>
            </SectionPanel>
          </el-tab-pane>
        </el-tabs>
      </div>
    </template>

    <div v-else class="empty-state">先完成一次验证，这里才会生成“推荐阈值、可执行结论、导出报表、带回检测”的完整链路。</div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import axios from "axios";
import type { UploadFile, UploadRawFile } from "element-plus";
import { apiClient } from "../api/client";
import GroupedBarChart from "../components/GroupedBarChart.vue";
import HeatmapChart from "../components/HeatmapChart.vue";
import LineChart from "../components/LineChart.vue";
import MultiLineChart from "../components/MultiLineChart.vue";
import RadarChart from "../components/RadarChart.vue";
import SectionPanel from "../components/SectionPanel.vue";
import SimpleBarChart from "../components/SimpleBarChart.vue";
import ConclusionCards from "../components/report/ConclusionCards.vue";
import TaskReportHeader from "../components/report/TaskReportHeader.vue";
import type { ModelOption, SampleOption } from "../stores/detectionStore";

type FeatureSchemeOption = { key: string; name: string; description: string; feature_count: number; features: string[] };
type ThresholdPoint = { threshold: number; attack_count: number; normal_count: number; attack_rate: number; high_risk_count: number; accuracy: number | null; precision: number | null; recall: number | null; f1_score: number | null };
type EvaluationResult = { model_key: string; model_name: string; feature_scheme: string; input_mode: string; filename: string; sample_key?: string | null; expected_label?: number | null; summary: { total_samples: number; high_risk_threshold: number; best_f1_threshold: number | null; best_f1_score: number | null }; threshold_points: ThresholdPoint[] };
type BenchmarkModel = { key: string; name: string; featureScheme: string; accuracy: number; precision: number; recall: number; f1: number; score: number };
type StrategyRecommendationResponse = {
  default_strategy: {
    model_key: string;
    model_name: string;
    feature_scheme: string;
    accuracy: number;
    precision: number;
    recall: number;
    f1_score: number;
    composite_score: number;
  };
  best_offline_strategy: {
    model_key: string;
    model_name: string;
    feature_scheme: string;
    accuracy: number;
    precision: number;
    recall: number;
    f1_score: number;
    composite_score: number;
  };
  feature_scheme_recommendation: {
    recommended_key: string;
    recommended_name: string;
    summary: string;
    badge: string;
    performance_gap: number;
    top20_best_model?: string | null;
    full57_best_model?: string | null;
  };
  strategy_summary: string;
  deployment_notes: string[];
};
type FeatureLabHeatmap = { x_labels: string[]; y_labels: string[]; values: number[][] };
type FeatureLabRankingItem = { name: string; value: number; signed_value?: number; dominant_label?: string | null };
type FeatureLabRedundancyPair = { left: string; right: string; correlation: number };
type FeatureLabSchemeSummary = {
  key: string;
  name: string;
  feature_count: number;
  selected_features: string[];
  best_model: string;
  best_f1_score: number;
  best_accuracy: number;
  average_f1_score: number;
  selection_reason: string[];
  representative_features: string[];
  importance_top10: Array<{ name: string; value: number }>;
  creation_mode?: string;
  description?: string;
  system_defined?: boolean;
  created_at?: string | null;
};
type FeatureLabBenchmark = {
  scheme_key: string;
  scheme_name: string;
  model_key: string;
  model_name: string;
  accuracy: number;
  precision: number;
  recall: number;
  f1_score: number;
};
type FeatureLabSchemeRecord = {
  key: string;
  name: string;
  description: string;
  task_type: string;
  creation_mode: string;
  feature_count: number;
  features: string[];
  system_defined: boolean;
  created_at?: string | null;
};
type FeatureLabSnapshot = {
  dataset_summary: {
    total_samples: number;
    feature_count: number;
    current_top20_overlap: number;
    attack_samples?: number;
    normal_samples?: number;
    label_count?: number;
    label_source?: string | null;
    label_distribution?: Array<{ name: string; value: number }>;
    custom_scheme_count?: number;
  };
  recommendation: {
    recommended_scheme_key: string;
    recommended_scheme_name: string;
    summary: string;
  };
  heatmap: FeatureLabHeatmap;
  label_correlation_ranking: FeatureLabRankingItem[];
  importance_ranking?: Array<{ name: string; value: number }>;
  redundancy_pairs: FeatureLabRedundancyPair[];
  scheme_summaries: FeatureLabSchemeSummary[];
  scheme_benchmarks: FeatureLabBenchmark[];
};
type FeatureLabRootSnapshot = FeatureLabSnapshot & {
  generated_at: string;
  behavior_lab?: FeatureLabSnapshot;
};

const router = useRouter();
const form = reactive({ inputMode: "sample", modelKey: "random_forest", featureScheme: "top20", sampleKey: "ctu13_attack", thresholdStart: 0.1, thresholdEnd: 0.95, steps: 9, highRiskThreshold: 0.85 });
const schemeBuilderForm = reactive({
  taskType: "binary",
  creationMode: "correlation_topk",
  schemeName: "Top15 Botnet 候选",
  topK: 15,
  description: "",
  features: [] as string[],
});
const models = ref<ModelOption[]>([]);
const samples = ref<SampleOption[]>([]);
const featureSchemes = ref<FeatureSchemeOption[]>([]);
const featureLabSnapshot = ref<FeatureLabRootSnapshot | null>(null);
const labSchemes = ref<FeatureLabSchemeRecord[]>([]);
const labFocusScheme = ref("top20");
const behaviorLabFocusScheme = ref("top20");
const selectedFile = ref<File | null>(null);
const evaluating = ref(false);
const evaluationResult = ref<EvaluationResult | null>(null);
const strategyRecommendation = ref<StrategyRecommendationResponse | null>(null);
const loadingLookups = ref(false);
const strategyLoading = ref(false);
const featureLabLoading = ref(false);
const schemeListLoading = ref(false);
const schemeMutationLoading = ref(false);
const deletingSchemeKey = ref("");
const activeLabTab = ref("feature");
const activeResultTab = ref("summary");
let evaluationAbortController: AbortController | null = null;

const featureSchemeMap = computed(() => new Map(featureSchemes.value.map((item) => [item.key, item])));
const featureCatalogOptions = computed(() => featureSchemes.value.find((item) => item.key === "full57")?.features ?? []);
const featureLabSchemeMap = computed(() => new Map((featureLabSnapshot.value?.scheme_summaries ?? []).map((item) => [item.key, item])));
const behaviorFeatureLab = computed(() => featureLabSnapshot.value?.behavior_lab ?? null);
const behaviorFeatureLabSchemeMap = computed(() => new Map((behaviorFeatureLab.value?.scheme_summaries ?? []).map((item) => [item.key, item])));
const labSchemeOptions = computed(() => (featureLabSnapshot.value?.scheme_summaries ?? []).map((item) => ({
  key: item.key,
  name: item.name,
})));
const behaviorLabSchemeOptions = computed(() => (behaviorFeatureLab.value?.scheme_summaries ?? []).map((item) => ({
  key: item.key,
  name: item.name,
})));
const availableModels = computed(() => models.value.filter((item) => item.available));
const currentSample = computed(() => samples.value.find((item) => item.key === form.sampleKey) ?? null);
const metricValue = (model: ModelOption, key: "accuracy" | "precision" | "recall" | "f1_score") => Number(model.metrics?.[key] ?? 0);
const percentLabel = (value: number, digits = 2) => `${(value * 100).toFixed(digits)}%`;
const thresholdText = (value: number) => value.toFixed(2);
const featureSchemeLabel = (key: string) => featureSchemeMap.value.get(key)?.name ?? key;
const currentFeatureSchemeHelp = computed(() => featureSchemeMap.value.get(form.featureScheme)?.description ?? "当前特征方案说明加载中。");
const creationModeLabel = (value: string) => {
  if (value === "correlation_topk") return "相关性 TopK";
  if (value === "importance_topk") return "重要性 TopK";
  if (value === "custom_manual") return "手工勾选";
  return value;
};
const labelSourceLabel = (value?: string | null) => {
  if (value === "pseudo-behavior-label") return "行为伪标签";
  if (value === "dataset-label") return "数据集原始标签";
  return value ?? "--";
};
const schemeBuilderHint = computed(() => {
  if (schemeBuilderForm.creationMode === "custom_manual") {
    return "手工方案会直接使用你勾选的特征集合，然后自动进入当前实验室的特征实验与模型实验。";
  }
  const taskLabel = schemeBuilderForm.taskType === "behavior" ? "行为细分" : "Botnet 检测";
  const modeLabel = creationModeLabel(schemeBuilderForm.creationMode);
  return `${taskLabel} · ${modeLabel} 会基于当前数据自动生成 ${schemeBuilderForm.topK} 维候选方案，创建后会立即重算实验室快照，过程可能需要几十秒。`;
});
const recommendedFeatureSchemeSummary = computed(() => {
  if (!featureLabSnapshot.value) return null;
  return featureLabSchemeMap.value.get(featureLabSnapshot.value.recommendation.recommended_scheme_key) ?? featureLabSnapshot.value.scheme_summaries[0] ?? null;
});
const featureHeatmap = computed(() => ({
  xLabels: featureLabSnapshot.value?.heatmap.x_labels ?? [],
  yLabels: featureLabSnapshot.value?.heatmap.y_labels ?? [],
  values: featureLabSnapshot.value?.heatmap.values ?? [],
}));
const labelCorrelationTop10 = computed(() => (featureLabSnapshot.value?.label_correlation_ranking ?? []).slice(0, 10).map((item) => ({
  name: item.name,
  value: Number(item.value.toFixed(4)),
})));
const recommendedSchemeImportanceTop10 = computed(() => (recommendedFeatureSchemeSummary.value?.importance_top10 ?? []).slice(0, 10).map((item) => ({
  name: item.name,
  value: Number(item.value.toFixed(4)),
})));
const redundancyInsights = computed(() => (featureLabSnapshot.value?.redundancy_pairs ?? []).slice(0, 5));
const featureLabSummaryCards = computed(() => {
  const snapshot = featureLabSnapshot.value;
  const recommended = recommendedFeatureSchemeSummary.value;
  if (!snapshot || !recommended) {
    return [
      { label: "推荐方案", value: "--", hint: "等待特征实验结果" },
      { label: "数据规模", value: "--", hint: "等待特征实验结果" },
      { label: "攻击样本", value: "--", hint: "等待特征实验结果" },
      { label: "当前 Top20 重合", value: "--", hint: "等待特征实验结果" },
    ];
  }
  return [
    { label: "推荐方案", value: snapshot.recommendation.recommended_scheme_name, hint: `${recommended.feature_count} 维 · 最佳模型 ${recommended.best_model}` },
    { label: "数据规模", value: String(snapshot.dataset_summary.total_samples), hint: `完整候选特征 ${snapshot.dataset_summary.feature_count} 维` },
    { label: "攻击 / 正常", value: `${snapshot.dataset_summary.attack_samples} / ${snapshot.dataset_summary.normal_samples}`, hint: "用于统一特征实验的数据分布" },
    { label: "当前 Top20 重合", value: `${snapshot.dataset_summary.current_top20_overlap}/20`, hint: "衡量现有默认方案与热力图排序的一致程度" },
  ];
});
const featureLabSchemeRows = computed(() => {
  const recommendedKey = featureLabSnapshot.value?.recommendation.recommended_scheme_key;
  return (featureLabSnapshot.value?.scheme_summaries ?? []).map((item) => ({
    name: item.name,
    bestModel: item.best_model,
    meta: `特征数 ${item.feature_count} · 最佳 F1 ${percentLabel(item.best_f1_score)} · 平均 F1 ${percentLabel(item.average_f1_score)}`,
    recommendation: item.key === recommendedKey ? "推荐方案" : item.key === "full57" ? "基线对照" : "候选扩展",
    reason: item.selection_reason[0] ?? "当前暂无补充说明。",
    valueTone: item.key === recommendedKey ? "evaluation-compare__value--better" : item.key === "full57" ? "evaluation-compare__value--watch" : "",
  }));
});
const behaviorRecommendedFeatureSchemeSummary = computed(() => {
  if (!behaviorFeatureLab.value) return null;
  return behaviorFeatureLabSchemeMap.value.get(behaviorFeatureLab.value.recommendation.recommended_scheme_key) ?? behaviorFeatureLab.value.scheme_summaries[0] ?? null;
});
const behaviorFeatureHeatmap = computed(() => ({
  xLabels: behaviorFeatureLab.value?.heatmap.x_labels ?? [],
  yLabels: behaviorFeatureLab.value?.heatmap.y_labels ?? [],
  values: behaviorFeatureLab.value?.heatmap.values ?? [],
}));
const behaviorLabelCorrelationTop10 = computed(() => (behaviorFeatureLab.value?.label_correlation_ranking ?? []).slice(0, 10).map((item) => ({
  name: item.dominant_label ? `${item.name} · ${item.dominant_label}` : item.name,
  value: Number(item.value.toFixed(4)),
})));
const behaviorRecommendedSchemeImportanceTop10 = computed(() => (behaviorRecommendedFeatureSchemeSummary.value?.importance_top10 ?? []).slice(0, 10).map((item) => ({
  name: item.name,
  value: Number(item.value.toFixed(4)),
})));
const behaviorRedundancyInsights = computed(() => (behaviorFeatureLab.value?.redundancy_pairs ?? []).slice(0, 5));
const behaviorFeatureLabSummaryCards = computed(() => {
  const snapshot = behaviorFeatureLab.value;
  const recommended = behaviorRecommendedFeatureSchemeSummary.value;
  if (!snapshot || !recommended) {
    return [
      { label: "细分推荐方案", value: "--", hint: "等待行为细分实验结果" },
      { label: "标签类别数", value: "--", hint: "等待行为细分实验结果" },
      { label: "标签来源", value: "--", hint: "等待行为细分实验结果" },
      { label: "当前 Top20 重合", value: "--", hint: "等待行为细分实验结果" },
    ];
  }
  return [
    { label: "细分推荐方案", value: snapshot.recommendation.recommended_scheme_name, hint: `${recommended.feature_count} 维 · 最佳模型 ${recommended.best_model}` },
    { label: "标签类别数", value: String(snapshot.dataset_summary.label_count ?? "--"), hint: `攻击样本 ${snapshot.dataset_summary.total_samples} 条` },
    { label: "标签来源", value: labelSourceLabel(snapshot.dataset_summary.label_source), hint: "当前细分实验的监督来源" },
    { label: "当前 Top20 重合", value: `${snapshot.dataset_summary.current_top20_overlap}/20`, hint: "衡量现有 Top20 与细分任务排序的一致程度" },
  ];
});
const behaviorFeatureLabSchemeRows = computed(() => {
  const recommendedKey = behaviorFeatureLab.value?.recommendation.recommended_scheme_key;
  return (behaviorFeatureLab.value?.scheme_summaries ?? []).map((item) => ({
    name: item.name,
    bestModel: item.best_model,
    meta: `特征数 ${item.feature_count} · 最佳 Macro-F1 ${percentLabel(item.best_f1_score)} · 平均 Macro-F1 ${percentLabel(item.average_f1_score)}`,
    recommendation: item.key === recommendedKey ? "细分推荐" : item.key === "full57" ? "细分基线" : "细分候选",
    reason: item.selection_reason[0] ?? "当前暂无补充说明。",
    valueTone: item.key === recommendedKey ? "evaluation-compare__value--better" : item.key === "full57" ? "evaluation-compare__value--watch" : "",
  }));
});
const activeLabSchemeSummary = computed(() => featureLabSchemeMap.value.get(labFocusScheme.value) ?? recommendedFeatureSchemeSummary.value);
const activeLabBenchmarks = computed(() => {
  const schemeKey = activeLabSchemeSummary.value?.key;
  if (!schemeKey) return [];
  return (featureLabSnapshot.value?.scheme_benchmarks ?? [])
    .filter((item) => item.scheme_key === schemeKey)
    .sort((left, right) => right.f1_score - left.f1_score);
});
const activeLabBestBenchmark = computed(() => activeLabBenchmarks.value[0] ?? null);
const labBenchmarkCategories = computed(() => activeLabBenchmarks.value.map((item) => item.model_name));
const labBenchmarkSeries = computed(() => [
  { name: "Accuracy", values: activeLabBenchmarks.value.map((item) => Number((item.accuracy * 100).toFixed(2))), color: "#1f6fb2" },
  { name: "Precision", values: activeLabBenchmarks.value.map((item) => Number((item.precision * 100).toFixed(2))), color: "#49a078" },
  { name: "Recall", values: activeLabBenchmarks.value.map((item) => Number((item.recall * 100).toFixed(2))), color: "#d25565" },
  { name: "F1", values: activeLabBenchmarks.value.map((item) => Number((item.f1_score * 100).toFixed(2))), color: "#d88922" },
]);
const labBenchmarkRows = computed(() => activeLabBenchmarks.value.map((item) => ({
  modelName: item.model_name,
  f1: percentLabel(item.f1_score),
  meta: `Accuracy ${percentLabel(item.accuracy)} · Precision ${percentLabel(item.precision)} · Recall ${percentLabel(item.recall)}`,
  recommendation: activeLabBestBenchmark.value?.model_key === item.model_key ? "当前最佳" : "保留对照",
  reason: activeLabBestBenchmark.value?.model_key === item.model_key ? "在当前特征方案下综合表现最好，适合进入正式候选。" : "可作为对照模型保留，用于说明同一特征方案下的性能差异。",
  valueTone: activeLabBestBenchmark.value?.model_key === item.model_key ? "evaluation-compare__value--better" : "",
})));
const activeBehaviorLabSchemeSummary = computed(() => behaviorFeatureLabSchemeMap.value.get(behaviorLabFocusScheme.value) ?? behaviorRecommendedFeatureSchemeSummary.value);
const activeBehaviorLabBenchmarks = computed(() => {
  const schemeKey = activeBehaviorLabSchemeSummary.value?.key;
  if (!schemeKey) return [];
  return (behaviorFeatureLab.value?.scheme_benchmarks ?? [])
    .filter((item) => item.scheme_key === schemeKey)
    .sort((left, right) => right.f1_score - left.f1_score);
});
const activeBehaviorLabBestBenchmark = computed(() => activeBehaviorLabBenchmarks.value[0] ?? null);
const behaviorLabBenchmarkCategories = computed(() => activeBehaviorLabBenchmarks.value.map((item) => item.model_name));
const behaviorLabBenchmarkSeries = computed(() => [
  { name: "Accuracy", values: activeBehaviorLabBenchmarks.value.map((item) => Number((item.accuracy * 100).toFixed(2))), color: "#1f6fb2" },
  { name: "Precision", values: activeBehaviorLabBenchmarks.value.map((item) => Number((item.precision * 100).toFixed(2))), color: "#49a078" },
  { name: "Recall", values: activeBehaviorLabBenchmarks.value.map((item) => Number((item.recall * 100).toFixed(2))), color: "#d25565" },
  { name: "Macro-F1", values: activeBehaviorLabBenchmarks.value.map((item) => Number((item.f1_score * 100).toFixed(2))), color: "#d88922" },
]);
const behaviorLabBenchmarkRows = computed(() => activeBehaviorLabBenchmarks.value.map((item) => ({
  modelName: item.model_name,
  f1: percentLabel(item.f1_score),
  meta: `Accuracy ${percentLabel(item.accuracy)} · Precision ${percentLabel(item.precision)} · Recall ${percentLabel(item.recall)}`,
  recommendation: activeBehaviorLabBestBenchmark.value?.model_key === item.model_key ? "当前最佳" : "保留对照",
  reason: activeBehaviorLabBestBenchmark.value?.model_key === item.model_key ? "在当前细分特征方案下 Macro-F1 最好，适合作为行为细分主候选。" : "可保留为对照，用于说明二级细分任务下模型差异。",
  valueTone: activeBehaviorLabBestBenchmark.value?.model_key === item.model_key ? "evaluation-compare__value--better" : "",
})));

const modelBenchmarks = computed<BenchmarkModel[]>(() => availableModels.value.map((item) => {
  const accuracy = metricValue(item, "accuracy");
  const precision = metricValue(item, "precision");
  const recall = metricValue(item, "recall");
  const f1 = metricValue(item, "f1_score");
  const featurePenalty = item.featureScheme === "full57" ? 0.0008 : 0;
  const runtimePenalty = ["xgboost", "lightgbm"].includes(item.value) ? 0.0005 : 0;
  return { key: item.value, name: item.label.replace("（当前不可用）", ""), featureScheme: item.featureScheme, accuracy, precision, recall, f1, score: 0.4 * f1 + 0.3 * recall + 0.2 * precision + 0.1 * accuracy - featurePenalty - runtimePenalty };
}));

const recommendedDeploymentModel = computed(() => {
  if (strategyRecommendation.value) {
    const item = strategyRecommendation.value.default_strategy;
    return {
      key: item.model_key,
      name: item.model_name,
      featureScheme: item.feature_scheme,
      accuracy: item.accuracy,
      precision: item.precision,
      recall: item.recall,
      f1: item.f1_score,
      score: item.composite_score,
    } satisfies BenchmarkModel;
  }
  return [...modelBenchmarks.value].sort((a, b) => b.score - a.score)[0] ?? null;
});
const bestOverallModel = computed(() => {
  if (strategyRecommendation.value) {
    const item = strategyRecommendation.value.best_offline_strategy;
    return {
      key: item.model_key,
      name: item.model_name,
      featureScheme: item.feature_scheme,
      accuracy: item.accuracy,
      precision: item.precision,
      recall: item.recall,
      f1: item.f1_score,
      score: item.composite_score,
    } satisfies BenchmarkModel;
  }
  return [...modelBenchmarks.value].sort((a, b) => b.f1 - a.f1)[0] ?? null;
});

const featureSchemeRecommendation = computed(() => {
  if (strategyRecommendation.value) {
    const item = strategyRecommendation.value.feature_scheme_recommendation;
    return {
      key: item.recommended_key,
      name: item.recommended_name,
      title: item.recommended_key === "top20" ? "Top20 更适合作为系统长期默认方案" : "当前 full57 的性能提升值得保留",
      summary: item.summary,
      badge: item.badge,
      top20Best: item.top20_best_model ? { name: item.top20_best_model } : null,
      full57Best: item.full57_best_model ? { name: item.full57_best_model } : null,
    };
  }
  const top20Best = [...modelBenchmarks.value.filter((item) => item.featureScheme === "top20")].sort((a, b) => b.f1 - a.f1)[0] ?? null;
  const full57Best = [...modelBenchmarks.value.filter((item) => item.featureScheme === "full57")].sort((a, b) => b.f1 - a.f1)[0] ?? null;
  const gap = (full57Best?.f1 ?? 0) - (top20Best?.f1 ?? 0);
  const recommendedKey = gap > 0.002 ? "full57" : "top20";
  return {
    key: recommendedKey,
    name: featureSchemeLabel(recommendedKey),
    title: recommendedKey === "top20" ? "Top20 更适合作为系统长期默认方案" : "当前 full57 的性能提升值得保留",
    summary: recommendedKey === "top20" ? `full57 的离线最优 F1 仅比 top20 高 ${percentLabel(Math.max(gap, 0), 2)}，不足以抵消更多特征带来的复杂度。` : `full57 相比 top20 的离线最优 F1 提升达到 ${percentLabel(gap, 2)}，更适合追求极限精度的部署。`,
    badge: recommendedKey === "top20" ? "推荐默认" : "精度优先",
    top20Best,
    full57Best,
  };
});

const recommendedDeploymentLabel = computed(() => recommendedDeploymentModel.value ? `${recommendedDeploymentModel.value.name} + ${featureSchemeLabel(recommendedDeploymentModel.value.featureScheme)}` : "--");
const strategySummary = computed(() => strategyRecommendation.value?.strategy_summary ?? (!recommendedDeploymentModel.value || !bestOverallModel.value ? "正在加载模型指标。" : recommendedDeploymentModel.value.key === bestOverallModel.value.key ? `${recommendedDeploymentLabel.value} 同时兼顾部署稳定性与离线精度，可以作为系统默认正式检测策略。` : `${recommendedDeploymentLabel.value} 更适合长期部署；如果只追求离线最优结果，可保留 ${bestOverallModel.value.name} + ${featureSchemeLabel(bestOverallModel.value.featureScheme)} 作为精度上限参考。`));
const strategyConclusion = computed(() => `默认建议：${recommendedDeploymentLabel.value}`);

const deploymentSummary = computed(() => recommendedDeploymentModel.value ? `综合权衡 F1、Recall、Precision、特征复杂度和运行依赖后，${recommendedDeploymentLabel.value} 更适合作为系统默认检测策略。` : "等待模型指标加载。");
const deploymentItems = computed(() => {
  if (strategyRecommendation.value?.deployment_notes?.length) {
    return strategyRecommendation.value.deployment_notes.map((item, index) => ({
      title: ["策略说明", "精度上限", "特征方案"][index] ?? `说明 ${index + 1}`,
      text: item,
    }));
  }
  return [
    { title: "为什么不是只看最高 F1", text: "实验评估要服务正式系统，所以会额外考虑特征维度与外部依赖，避免把最难维护的方案直接塞到默认检测里。" },
    { title: "默认部署建议", text: recommendedDeploymentModel.value ? `建议把 ${recommendedDeploymentModel.value.name} 作为正式检测默认模型，保持较高精度的同时降低运行复杂度。` : "等待模型信息加载完成。" },
    { title: "精度上限保留", text: bestOverallModel.value ? `${bestOverallModel.value.name} 仍保留为离线精度上限参考，适合做论文对照或补充实验。` : "等待模型信息加载完成。" },
  ];
});

const strategyCards = computed(() => [
  { label: "系统默认策略", value: recommendedDeploymentModel.value?.name ?? "--", hint: recommendedDeploymentModel.value ? `特征方案：${featureSchemeLabel(recommendedDeploymentModel.value.featureScheme)} · F1 ${percentLabel(recommendedDeploymentModel.value.f1)}` : "等待模型加载" },
  { label: "离线精度上限", value: bestOverallModel.value?.name ?? "--", hint: bestOverallModel.value ? `特征方案：${featureSchemeLabel(bestOverallModel.value.featureScheme)} · F1 ${percentLabel(bestOverallModel.value.f1)}` : "等待模型加载" },
  { label: "推荐特征方案", value: featureSchemeRecommendation.value.name, hint: featureSchemeRecommendation.value.summary },
  { label: "当前验证目标", value: form.inputMode === "sample" ? currentSample.value?.name ?? "样例验证" : "上传流量观察", hint: scenarioGuide.value.summary },
]);

const benchmarkCategories = computed(() => modelBenchmarks.value.map((item) => item.name));
const benchmarkSeries = computed(() => [
  { name: "Accuracy", values: modelBenchmarks.value.map((item) => Number((item.accuracy * 100).toFixed(2))), color: "#1f6fb2" },
  { name: "Precision", values: modelBenchmarks.value.map((item) => Number((item.precision * 100).toFixed(2))), color: "#49a078" },
  { name: "Recall", values: modelBenchmarks.value.map((item) => Number((item.recall * 100).toFixed(2))), color: "#d25565" },
  { name: "F1", values: modelBenchmarks.value.map((item) => Number((item.f1 * 100).toFixed(2))), color: "#d88922" },
]);

const strategyRadarSeries = computed(() => {
  const series: Array<{ name: string; values: number[]; color: string }> = [];
  if (recommendedDeploymentModel.value) {
    series.push({ name: `${recommendedDeploymentModel.value.name}（默认）`, values: [recommendedDeploymentModel.value.accuracy * 100, recommendedDeploymentModel.value.precision * 100, recommendedDeploymentModel.value.recall * 100, recommendedDeploymentModel.value.f1 * 100], color: "#1f6fb2" });
  }
  if (bestOverallModel.value && bestOverallModel.value.key !== recommendedDeploymentModel.value?.key) {
    series.push({ name: `${bestOverallModel.value.name}（上限）`, values: [bestOverallModel.value.accuracy * 100, bestOverallModel.value.precision * 100, bestOverallModel.value.recall * 100, bestOverallModel.value.f1 * 100], color: "#d88922" });
  }
  return series;
});

const featureSchemeRows = computed(() => {
  const recommendedKey = featureSchemeRecommendation.value.key;
  return [
    { name: featureSchemeLabel("top20"), bestModel: featureSchemeRecommendation.value.top20Best?.name ?? "--", meta: `特征数 ${featureSchemeMap.value.get("top20")?.feature_count ?? 20} · 最优 F1 ${featureSchemeRecommendation.value.top20Best ? percentLabel(featureSchemeRecommendation.value.top20Best.f1) : "--"}`, recommendation: recommendedKey === "top20" ? "推荐默认" : "保留对照", reason: recommendedKey === "top20" ? "关键特征更少、解释成本更低，适合正式检测长期使用。" : "可作为轻量对照，但当前不是最佳精度方案。", valueTone: recommendedKey === "top20" ? "evaluation-compare__value--better" : "" },
    { name: featureSchemeLabel("full57"), bestModel: featureSchemeRecommendation.value.full57Best?.name ?? "--", meta: `特征数 ${featureSchemeMap.value.get("full57")?.feature_count ?? 57} · 最优 F1 ${featureSchemeRecommendation.value.full57Best ? percentLabel(featureSchemeRecommendation.value.full57Best.f1) : "--"}`, recommendation: recommendedKey === "full57" ? "推荐默认" : "精度上限", reason: recommendedKey === "full57" ? "性能提升已经足够明显，值得保留为正式策略。" : "更适合保留为离线对照或极限精度实验。", valueTone: recommendedKey === "full57" ? "evaluation-compare__value--better" : "evaluation-compare__value--watch" },
  ];
});

const scenarioGuide = computed(() => {
  if (form.inputMode === "upload") {
    return {
      title: "上传流量观察模式",
      summary: "上传流量通常没有真实标签，因此更应该关注阈值变化趋势，而不是强行追求单一指标。",
      badge: "趋势观察",
      tone: "info",
      items: [
        { title: "优先看攻击占比变化", text: "如果阈值稍微上调，攻击占比就急剧下降，说明当前流量里存在一批边界样本，需要谨慎定阈值。" },
        { title: "高危阈值用于分层", text: "高危阈值不是二分类阈值的替代，而是为了把真正需要优先响应的流量筛出来。" },
        { title: "结论属于观察性建议", text: "上传模式下给出的阈值建议更像经验建议，最终还要结合业务容忍度和误报成本确认。" },
      ],
      meta: ["无标签", "观察性建议", "适合真实流量预判"],
    };
  }

  if (form.sampleKey === "ctu13_normal") {
    return {
      title: "正常样例校准",
      summary: "这轮验证的重点是把误报压下去，理想结果是正常样例在推荐阈值下不被误判为攻击。",
      badge: "误报控制",
      tone: "success",
      items: [
        { title: "优先目标", text: "优先关注 attack_count 是否压到 0，以及 Accuracy 是否保持高位。" },
        { title: "阈值方向", text: "如果正常样例在较低阈值下出现误报，可以逐步抬高阈值，找到最早清零误报的点。" },
        { title: "上线意义", text: "这能帮助系统避免把正常流量频繁打成 Botnet，减少误报问题。" },
      ],
      meta: ["Normal 样例", "误报压制", "阈值宜偏稳"],
    };
  }

  if (form.sampleKey === "ctu13_mixed_typical") {
    return {
      title: "混合样例联调",
      summary: "这轮验证用于观察系统在正常流量与多类攻击同时出现时的整体判定表现，更适合联调真实使用场景。",
      badge: "混合验证",
      tone: "info",
      items: [
        { title: "优先目标", text: "重点看攻击占比、高危数量和行为类型分布是否足够丰富，而不是单独追一个标签指标。" },
        { title: "阈值方向", text: "建议优先选取攻击占比变化较平稳、且高危流量仍能明显保留的阈值区间。" },
        { title: "上线意义", text: "它更接近真实系统输入，适合同时联调二分类检测、行为细分分析和模型对比展示。" },
      ],
      meta: ["Mixed 样例", "联调整体验证", "适合真实场景预演"],
    };
  }

  return {
    title: "攻击样例校准",
    summary: "这轮验证重点是保持召回，不要因为阈值过高把本该识别出的攻击流量漏掉。",
    badge: "召回优先",
    tone: "warning",
    items: [
      { title: "优先目标", text: "重点看 Recall 和 F1，在攻击样例里阈值过高通常会直接造成漏检。" },
      { title: "阈值方向", text: "推荐优先选择“保持最高召回的前提下，尽量更高的阈值”，这样兼顾检出率和部署稳健性。" },
      { title: "上线意义", text: "这能保证 Botnet 主流量不会在正式系统里被漏掉，符合系统核心目标。" },
    ],
    meta: ["Attack 样例", "Recall 优先", "适合校准攻击阈值"],
  };
});

const thresholdLabels = computed(() => (evaluationResult.value?.threshold_points ?? []).map((item) => item.threshold.toFixed(2)));
const attackRatePoints = computed(() => (evaluationResult.value?.threshold_points ?? []).map((item) => ({ label: item.threshold.toFixed(2), value: item.attack_rate })));
const highRiskPoints = computed(() => (evaluationResult.value?.threshold_points ?? []).map((item) => ({ label: item.threshold.toFixed(2), value: item.high_risk_count })));
const metricSeries = computed(() => {
  const points = evaluationResult.value?.threshold_points ?? [];
  if (!points.some((item) => item.f1_score !== null)) return [];
  return [
    { name: "Precision", values: points.map((item) => Number(item.precision ?? 0) * 100), color: "#49a078" },
    { name: "Recall", values: points.map((item) => Number(item.recall ?? 0) * 100), color: "#1f6fb2" },
    { name: "F1", values: points.map((item) => Number(item.f1_score ?? 0) * 100), color: "#d88922" },
  ];
});

const thresholdAdvice = computed(() => {
  const result = evaluationResult.value;
  if (!result || result.threshold_points.length === 0) return { title: "等待阈值扫描", summary: "完成一轮验证后，这里会自动给出推荐阈值。", badge: "待生成", threshold: 0.5, thresholdLabel: "0.50", highRiskLabel: thresholdText(form.highRiskThreshold), items: [] as Array<{ title: string; text: string }> };
  const points = result.threshold_points;
  if (result.expected_label === 0) {
    const selected = points.filter((item) => item.attack_count === 0)[0] ?? [...points].sort((a, b) => a.attack_rate - b.attack_rate)[0];
    return { title: `推荐把攻击判定阈值设为 ${thresholdText(selected.threshold)}`, summary: selected.attack_count === 0 ? "这是最早把正常样例误报压到 0 的阈值点，适合做正式系统的误报控制起点。" : "扫描区间内尚未完全清零误报，因此先选择当前误报最低的阈值点作为建议起点。", badge: "误报优先", threshold: selected.threshold, thresholdLabel: thresholdText(selected.threshold), highRiskLabel: thresholdText(result.summary.high_risk_threshold), items: [{ title: "推荐依据", text: `该阈值下攻击占比为 ${selected.attack_rate}% ，高风险流量数为 ${selected.high_risk_count}。` }, { title: "适用目标", text: "适合在正常流量样例上优先控制误报，避免把大量正常流量误判成 Botnet。" }, { title: "落地建议", text: "可先把这个阈值带回检测页，再结合真实上传流量观察是否需要小幅回调。" }] };
  }
  if (result.expected_label === 1) {
    const maxRecall = Math.max(...points.map((item) => Number(item.recall ?? 0)));
    const candidates = points.filter((item) => Number(item.recall ?? 0) === maxRecall);
    const selected = candidates[candidates.length - 1] ?? points[0];
    return { title: `推荐把攻击判定阈值设为 ${thresholdText(selected.threshold)}`, summary: "这里优先选择“保持最高召回的前提下更高的阈值”，这样既保住检出率，又避免阈值过低带来额外噪声。", badge: "召回优先", threshold: selected.threshold, thresholdLabel: thresholdText(selected.threshold), highRiskLabel: thresholdText(result.summary.high_risk_threshold), items: [{ title: "推荐依据", text: `该阈值下 Recall 为 ${percentLabel(Number(selected.recall ?? 0))}，F1 为 ${percentLabel(Number(selected.f1_score ?? 0))}。` }, { title: "适用目标", text: "适合攻击样例校准，确保正式系统不会因为阈值过高漏掉关键攻击流量。" }, { title: "落地建议", text: "若后续在正常样例上误报偏高，再在这个阈值附近做小范围微调。" }] };
  }
  let selected = points[Math.floor(points.length / 2)] ?? points[0];
  let maxDrop = Number.NEGATIVE_INFINITY;
  let maxIndex = 0;
  for (let index = 0; index < points.length - 1; index += 1) {
    const drop = points[index].attack_rate - points[index + 1].attack_rate;
    if (drop > maxDrop) { maxDrop = drop; maxIndex = index + 1; }
  }
  selected = points[maxIndex] ?? selected;
  return { title: `建议先从 ${thresholdText(selected.threshold)} 开始观察`, summary: "上传模式没有真实标签，因此系统选取攻击占比变化最明显之后的阈值点，作为观察性起点。", badge: "观察建议", threshold: selected.threshold, thresholdLabel: thresholdText(selected.threshold), highRiskLabel: thresholdText(result.summary.high_risk_threshold), items: [{ title: "推荐依据", text: "该阈值位于攻击占比变化最明显的区段之后，更适合作为首次真实流量观察点。" }, { title: "适用目标", text: "适合无标签上传流量的首轮验证，用来观察阈值升高后系统如何从“宽松”转向“保守”。" }, { title: "落地建议", text: "后续可以在这个点附近做更细粒度扫描，逐步形成适合系统的数据策略。" }] };
});

const evaluationSummary = computed(() => !evaluationResult.value ? "等待实验结果。" : `共扫描 ${evaluationResult.value.threshold_points.length} 个阈值点，当前建议把攻击判定阈值从 ${thresholdAdvice.value.thresholdLabel} 开始落地，并继续保留 ${thresholdAdvice.value.highRiskLabel} 作为高危分层阈值。`);
const evaluationTone = computed(() => !evaluationResult.value ? "neutral" : evaluationResult.value.expected_label === 0 ? "safe" : evaluationResult.value.expected_label === 1 ? "danger" : "neutral");
const evaluationTipTone = computed(() => evaluationTone.value === "safe" ? "success" : evaluationTone.value === "danger" ? "warning" : "info");
const evaluationCards = computed(() => !evaluationResult.value ? [] : [
  { label: "推荐攻击阈值", value: thresholdAdvice.value.thresholdLabel, hint: `高危阈值：${thresholdAdvice.value.highRiskLabel}` },
  { label: "扫描范围", value: `${thresholdText(form.thresholdStart)} - ${thresholdText(form.thresholdEnd)}`, hint: `${evaluationResult.value.threshold_points.length} 个点 · 总样本 ${evaluationResult.value.summary.total_samples}` },
  { label: "最佳 F1 / 当前模式", value: evaluationResult.value.summary.best_f1_score !== null ? percentLabel(Number(evaluationResult.value.summary.best_f1_score)) : "观察模式", hint: evaluationResult.value.expected_label == null ? "上传模式无真实标签" : "样例标签已知" },
  { label: "本轮验证配置", value: featureSchemeLabel(evaluationResult.value.feature_scheme), hint: `${evaluationResult.value.model_name} · ${evaluationResult.value.filename}` },
]);
const evaluationObservationTitle = computed(() => !evaluationResult.value ? "等待实验结果" : evaluationResult.value.expected_label === 0 ? "这轮实验主要帮助你压误报" : evaluationResult.value.expected_label === 1 ? "这轮实验主要帮助你保召回" : "这轮实验主要帮助你缩小观察区间");
const evaluationObservationSummary = computed(() => !evaluationResult.value ? "等待实验结果。" : `推荐阈值 ${thresholdAdvice.value.thresholdLabel} 不是终点，而是下一轮正式检测与真实流量验证的起点。`);
const evaluationObservations = computed(() => !evaluationResult.value ? [] : [
  { title: "本轮最重要结论", text: thresholdAdvice.value.summary },
  { title: "建议带回检测页的参数", text: `模型建议使用 ${evaluationResult.value.model_name}，攻击阈值建议先用 ${thresholdAdvice.value.thresholdLabel}，高危阈值保持 ${thresholdAdvice.value.highRiskLabel}。` },
  { title: "下一步怎么用", text: "点击“按本次建议去检测”即可把当前模型、特征方案和阈值直接带回正式检测入口。" },
]);

const preventAutoUpload = () => false;
const handleFileChange = (uploadFile: UploadFile) => { selectedFile.value = (uploadFile.raw as UploadRawFile | undefined) ?? null; };

const loadModels = async () => {
  const { data } = await apiClient.get("/models");
  models.value = data.map((item: Record<string, unknown>) => ({ label: `${String(item.name)}${item.available ? "" : "（当前不可用）"}`, value: String(item.key), available: Boolean(item.available), featureScheme: String(item.feature_scheme), metrics: (item.metrics ?? {}) as Record<string, string> }));
  if (!availableModels.value.find((item) => item.value === form.modelKey) && availableModels.value[0]) form.modelKey = availableModels.value[0].value;
};
const loadSamples = async () => { const { data } = await apiClient.get("/samples"); samples.value = data; };
const loadFeatures = async () => { const { data } = await apiClient.get("/features"); featureSchemes.value = data; };
const loadStrategyRecommendation = async () => {
  strategyLoading.value = true;
  try {
    const { data } = await apiClient.get("/strategy/recommendation");
    strategyRecommendation.value = data as StrategyRecommendationResponse;
  } finally {
    strategyLoading.value = false;
  }
};
const applyFeatureLabSnapshot = (data: FeatureLabRootSnapshot) => {
  featureLabSnapshot.value = data;
  const availableSchemeKeys = new Set(data.scheme_summaries.map((item) => item.key));
  if (!availableSchemeKeys.has(labFocusScheme.value)) {
    labFocusScheme.value = data.recommendation.recommended_scheme_key ?? data.scheme_summaries[0]?.key ?? "top20";
  }
  const behaviorSchemeKeys = new Set((data.behavior_lab?.scheme_summaries ?? []).map((item) => item.key));
  if (behaviorSchemeKeys.size > 0 && !behaviorSchemeKeys.has(behaviorLabFocusScheme.value)) {
    behaviorLabFocusScheme.value = data.behavior_lab?.recommendation.recommended_scheme_key ?? data.behavior_lab?.scheme_summaries[0]?.key ?? "top20";
  }
};
const loadFeatureLabSchemes = async () => {
  schemeListLoading.value = true;
  try {
    const { data } = await apiClient.get("/lab/feature-schemes");
    labSchemes.value = data as FeatureLabSchemeRecord[];
  } finally {
    schemeListLoading.value = false;
  }
};
const loadFeatureLabSnapshot = async (forceRefresh = false) => {
  featureLabLoading.value = true;
  try {
    const { data } = await apiClient.get("/lab/feature-selection", { params: forceRefresh ? { refresh: true } : undefined });
    applyFeatureLabSnapshot(data as FeatureLabRootSnapshot);
  } finally {
    featureLabLoading.value = false;
  }
};

const refreshLookups = async (showToast = true) => {
  loadingLookups.value = true;
  const results = await Promise.allSettled([
    loadModels(),
    loadSamples(),
    loadFeatures(),
    loadFeatureLabSchemes(),
  ]);
  loadingLookups.value = false;

  const failedCount = results.filter((item) => item.status === "rejected").length;
  void loadStrategyRecommendation().catch(() => {
    if (!strategyRecommendation.value) {
      ElMessage.warning("策略建议加载较慢，当前先显示基础评估配置。");
    }
  });
  void loadFeatureLabSnapshot(showToast).catch(() => {
    if (!featureLabSnapshot.value) {
      ElMessage.warning("特征筛选实验加载失败，当前先显示模型与阈值评估。");
    }
  });

  if (failedCount === 0) {
    if (showToast) {
      ElMessage.success("评估配置已刷新。");
    }
    return;
  }

  if (failedCount === results.length) {
    ElMessage.error("评估配置加载失败，请确认后端服务已启动。");
    return;
  }

  ElMessage.warning(`部分评估配置加载失败，已降级显示可用内容（失败 ${failedCount} 项）。`);
};

const createLabScheme = async () => {
  if (!schemeBuilderForm.schemeName.trim()) return ElMessage.warning("请先填写方案名称。");
  if (schemeBuilderForm.creationMode === "custom_manual" && schemeBuilderForm.features.length < 3) {
    return ElMessage.warning("手工候选方案至少需要 3 个特征。");
  }
  schemeMutationLoading.value = true;
  try {
    const payload: Record<string, unknown> = {
      scheme_name: schemeBuilderForm.schemeName.trim(),
      task_type: schemeBuilderForm.taskType,
      creation_mode: schemeBuilderForm.creationMode,
      top_k: schemeBuilderForm.creationMode === "custom_manual" ? null : schemeBuilderForm.topK,
      features: schemeBuilderForm.creationMode === "custom_manual" ? schemeBuilderForm.features : [],
      description: schemeBuilderForm.description.trim(),
    };
    const { data } = await apiClient.post("/lab/feature-schemes", payload, { timeout: 300000 });
    applyFeatureLabSnapshot(data.snapshot as FeatureLabRootSnapshot);
    await loadFeatureLabSchemes();
    const taskDefaultName = schemeBuilderForm.taskType === "behavior" ? "Top15 行为候选" : "Top15 Botnet 候选";
    schemeBuilderForm.schemeName = taskDefaultName;
    schemeBuilderForm.description = "";
    schemeBuilderForm.features = [];
    activeLabTab.value = "feature";
    ElMessage.success(`候选方案 ${String(data.scheme?.name ?? "")} 已创建并纳入实验室。`);
  } catch (error) {
    const detail = axios.isAxiosError(error) && error.response?.data?.detail ? String(error.response.data.detail) : "请检查当前实验室配置。";
    ElMessage.error(`创建候选方案失败：${detail}`);
  } finally {
    schemeMutationLoading.value = false;
  }
};

const removeLabScheme = async (scheme: FeatureLabSchemeRecord) => {
  try {
    await ElMessageBox.confirm(`删除候选方案“${scheme.name}”后，这套方案会从实验室对比中移除。确定继续吗？`, "删除候选方案", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
  } catch {
    return;
  }

  deletingSchemeKey.value = scheme.key;
  try {
    const { data } = await apiClient.delete(`/lab/feature-schemes/${scheme.key}`, { timeout: 300000 });
    applyFeatureLabSnapshot(data.snapshot as FeatureLabRootSnapshot);
    labSchemes.value = labSchemes.value.filter((item) => item.key !== scheme.key);
    ElMessage.success("候选方案已删除。");
  } catch (error) {
    const detail = axios.isAxiosError(error) && error.response?.data?.detail ? String(error.response.data.detail) : "请稍后重试。";
    ElMessage.error(`删除候选方案失败：${detail}`);
  } finally {
    deletingSchemeKey.value = "";
  }
};

const runEvaluation = async () => {
  if (form.inputMode === "upload" && !selectedFile.value) return ElMessage.warning("请先选择一个流量文件。");
  if (form.thresholdEnd <= form.thresholdStart) return ElMessage.warning("阈值终点必须大于阈值起点。");
  evaluationAbortController?.abort();
  const controller = new AbortController();
  evaluationAbortController = controller;
  evaluating.value = true;
  try {
    const formData = new FormData();
    formData.append("input_mode", form.inputMode);
    formData.append("model_key", form.modelKey);
    formData.append("feature_scheme", form.featureScheme);
    formData.append("threshold_start", String(form.thresholdStart));
    formData.append("threshold_end", String(form.thresholdEnd));
    formData.append("steps", String(form.steps));
    formData.append("high_risk_threshold", String(form.highRiskThreshold));
    if (form.inputMode === "sample") formData.append("sample_key", form.sampleKey); else formData.append("file", selectedFile.value as Blob);
    const response = await apiClient.post("/evaluate/threshold-scan", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      signal: controller.signal,
      timeout: 120000,
    });
    evaluationResult.value = response.data as EvaluationResult;
    activeResultTab.value = "summary";
    ElMessage.success("模型验证完成。");
  } catch (error) {
    if (axios.isAxiosError(error) && error.code === "ERR_CANCELED") return;
    const detail = axios.isAxiosError(error) && error.response?.data?.detail ? String(error.response.data.detail) : "请检查后端服务或输入参数。";
    ElMessage.error(`实验评估失败：${detail}`);
  } finally {
    if (evaluationAbortController === controller) {
      evaluationAbortController = null;
    }
    evaluating.value = false;
  }
};

const openDetectWithDefaultStrategy = async () => {
  if (!recommendedDeploymentModel.value) return ElMessage.warning("默认策略尚未加载完成。");
  await router.push({ path: "/detect", query: { source: "evaluation", modelKey: recommendedDeploymentModel.value.key, featureScheme: recommendedDeploymentModel.value.featureScheme, threshold: "0.50", highRiskThreshold: String(form.highRiskThreshold), inputMode: form.inputMode, sampleKey: form.inputMode === "sample" ? form.sampleKey : undefined } });
};

const openDetectWithScanStrategy = async () => {
  if (!evaluationResult.value) return ElMessage.warning("请先完成一轮验证。");
  await router.push({ path: "/detect", query: { source: "evaluation", modelKey: evaluationResult.value.model_key, featureScheme: evaluationResult.value.feature_scheme, threshold: String(thresholdAdvice.value.threshold), highRiskThreshold: String(evaluationResult.value.summary.high_risk_threshold), inputMode: evaluationResult.value.input_mode, sampleKey: evaluationResult.value.sample_key ?? undefined } });
};

const downloadEvaluationCsv = () => {
  if (!evaluationResult.value) return ElMessage.warning("请先完成一轮验证。");
  const rows = evaluationResult.value.threshold_points.map((item) => [item.threshold, item.attack_count, item.normal_count, item.attack_rate, item.high_risk_count, item.accuracy ?? "", item.precision ?? "", item.recall ?? "", item.f1_score ?? ""].join(","));
  const csv = [["threshold", "attack_count", "normal_count", "attack_rate", "high_risk_count", "accuracy", "precision", "recall", "f1_score"].join(","), ...rows].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `evaluation_${evaluationResult.value.model_key}_${Date.now()}.csv`;
  link.click();
  window.URL.revokeObjectURL(url);
};

watch(() => form.modelKey, (modelKey) => {
  const model = availableModels.value.find((item) => item.value === modelKey);
  if (model) form.featureScheme = model.featureScheme;
});

watch(() => schemeBuilderForm.taskType, (taskType) => {
  schemeBuilderForm.schemeName = taskType === "behavior" ? "Top15 行为候选" : "Top15 Botnet 候选";
});

onMounted(() => {
  void refreshLookups(false);
});

onBeforeUnmount(() => {
  evaluationAbortController?.abort();
  evaluationAbortController = null;
});
</script>

<template>
  <el-container class="shell">
    <el-aside width="248px" class="shell__aside">
      <div class="brand">
        <div class="brand__badge">BD</div>
        <div>
          <div class="brand__title">Botnet Detector ML</div>
          <div class="brand__subtitle">僵尸网络检测与行为分析系统</div>
        </div>
      </div>
      <el-menu
        :default-active="route.path"
        class="menu"
        router
        background-color="transparent"
        text-color="#d7e3f6"
        active-text-color="#fff8dc"
      >
        <el-menu-item index="/dashboard">工作台</el-menu-item>
        <el-menu-item index="/detect">流量检测</el-menu-item>
        <el-menu-item index="/analysis">威胁分析</el-menu-item>
        <el-menu-item index="/evaluation">实验评估</el-menu-item>
        <el-menu-item index="/results">任务记录</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="shell__header">
        <div>
          <div class="shell__eyebrow">Botnet Detector ML</div>
          <div class="shell__heading">基于机器学习的僵尸网络检测系统</div>
        </div>
        <div class="shell__header-meta">
          <span>工作台总览</span>
          <span>流量检测</span>
          <span>威胁分析</span>
          <span>实验评估</span>
          <span>任务记录</span>
        </div>
      </el-header>
      <el-main class="shell__main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { useRoute } from "vue-router";

const route = useRoute();
</script>

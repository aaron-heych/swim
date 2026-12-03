<template>
  <el-result icon="warning" title="404" sub-title="页面不存在或已移除">
    <template #extra>
      <el-button type="primary" @click="$router.back()">返回</el-button>
      <el-button @click="$router.replace('/')">回到首页</el-button>
    </template>
  </el-result>
</template>

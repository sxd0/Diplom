<script setup lang="ts">
defineProps<{ content: any }>();
</script>
<template>
  <article class="resume-paper">
    <h2>{{ content.name || "Ваше имя" }}</h2>
    <h3>{{ content.role || "Целевая должность" }}</h3>
    <p class="paper-contact">
      {{
        [content.email, content.phone, content.city].filter(Boolean).join(" · ")
      }}
    </p>
    <template v-if="content.summary"
      ><h4>О себе</h4>
      <p class="preserve">{{ content.summary }}</p></template
    ><template v-if="content.skills?.length"
      ><h4>Ключевые навыки</h4>
      <p>{{ content.skills.join(" · ") }}</p></template
    ><template v-if="content.facts?.length"
      ><h4>Опыт и проекты</h4>
      <section v-for="fact in content.facts" :key="fact.id">
        <strong>{{ fact.title }}</strong>
        <p class="paper-contact">
          {{ fact.organization }}
          <span v-if="fact.period">· {{ fact.period }}</span>
        </p>
        <p class="preserve">{{ fact.description }}</p>
      </section></template
    ><template v-if="content.education"
      ><h4>Образование</h4>
      <p class="preserve">{{ content.education }}</p></template
    >
  </article>
</template>

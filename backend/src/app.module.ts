import { Module } from '@nestjs/common';
import { ConfigModule } from '@nestjs/config';
import { HttpModule } from '@nestjs/axios';
import { AiEngineClient } from './ai-engine/ai-engine.client';
import { ApiController } from './api.controller';

@Module({
  imports: [
    ConfigModule.forRoot({ isGlobal: true, envFilePath: '.env' }),
    HttpModule.register({ maxRedirects: 0 }),
  ],
  controllers: [ApiController],
  providers: [AiEngineClient],
})
export class AppModule {}

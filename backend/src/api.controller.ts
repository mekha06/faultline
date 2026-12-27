import { Body, Controller, Get, HttpCode, HttpStatus, Param, Post, Query, ParseUUIDPipe } from '@nestjs/common';
import { IsBoolean, IsNotEmpty, IsString, MaxLength, MinLength } from 'class-validator';
import { AiEngineClient } from './ai-engine/ai-engine.client';

class MonitorStartDto {
  @IsBoolean() remediation_enabled = false;
}
class InvestigationDto {
  @IsString() @MinLength(1) @MaxLength(4000) query!: string;
}
class OperatorDto {
  @IsString() @MinLength(1) @MaxLength(120) operator!: string;
}
class RejectDto extends OperatorDto {
  @IsString() @IsNotEmpty() @MaxLength(1000) reason!: string;
}

@Controller()
export class ApiController {
  constructor(private readonly engine: AiEngineClient) {}

  @Get('health') health() { return this.engine.request('GET', '/health'); }
  @Get('infrastructure') infrastructure() { return this.engine.request('GET', '/infrastructure'); }
  @Get('metrics') metrics(@Query('service') service = 'all', @Query('metric') metric?: string) {
    return this.engine.request('GET', '/metrics', undefined, { service, metric });
  }
  @Get('monitor/status') monitorStatus() { return this.engine.request('GET', '/monitor/status'); }
  @Post('monitor/start') @HttpCode(HttpStatus.OK) monitorStart(@Body() body: MonitorStartDto) { return this.engine.request('POST', '/monitor/start', body); }
  @Post('monitor/stop') @HttpCode(HttpStatus.OK) monitorStop() { return this.engine.request('POST', '/monitor/stop'); }
  @Get('incidents') incidents(@Query('status') status?: string, @Query('limit') limit?: string) {
    return this.engine.request('GET', '/incidents', undefined, { status, limit });
  }
  @Get('incidents/:id') incident(@Param('id', ParseUUIDPipe) id: string) { return this.engine.request('GET', `/incidents/${id}`); }
  @Post('investigations') @HttpCode(HttpStatus.ACCEPTED) investigation(@Body() body: InvestigationDto) { return this.engine.request('POST', '/investigations', body); }
  @Get('investigations') investigations(@Query('limit') limit?: string) { return this.engine.request('GET', '/investigations', undefined, { limit }); }
  @Get('investigations/:id') investigationStatus(@Param('id', ParseUUIDPipe) id: string) { return this.engine.request('GET', `/investigations/${id}`); }
  @Get('remediations') remediations(@Query('status') status?: string) { return this.engine.request('GET', '/remediations', undefined, { status }); }
  @Get('remediations/:id') remediation(@Param('id', ParseUUIDPipe) id: string) { return this.engine.request('GET', `/remediations/${id}`); }
  @Post('remediations/:id/approve') @HttpCode(HttpStatus.ACCEPTED) approve(@Param('id', ParseUUIDPipe) id: string, @Body() body: OperatorDto) {
    return this.engine.request('POST', `/remediations/${id}/approve`, body);
  }
  @Post('remediations/:id/reject') @HttpCode(HttpStatus.OK) reject(@Param('id', ParseUUIDPipe) id: string, @Body() body: RejectDto) {
    return this.engine.request('POST', `/remediations/${id}/reject`, body);
  }
}
